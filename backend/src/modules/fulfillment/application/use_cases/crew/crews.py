"""
Lists, creates, changes, archives, restores and places crews. A crew's
members must be active personal accounts and its methods must exist. A
lead with write:crew_capacity may change the members of the crews they
lead but not the leads, and nothing else of the crew.
"""

from dataclasses import dataclass

from src.modules.catalogue.domain.errors import FabricationMethodNotFoundError
from src.modules.catalogue.domain.errors import InspectionMethodNotFoundError
from src.modules.catalogue.ports.outbound.catalogue_queries import IFabricationMethodQueries
from src.modules.catalogue.ports.outbound.catalogue_queries import IInspectionMethodQueries
from src.modules.fulfillment.application.dto.crew_dto import CrewResult
from src.modules.fulfillment.application.dto.crew_dto import SaveCrewCommand
from src.modules.fulfillment.application.mappers.crew_mapper import crew_result
from src.modules.fulfillment.domain.entities.crew import Crew
from src.modules.fulfillment.domain.entities.crew import CrewMember
from src.modules.fulfillment.domain.errors import CrewNotFoundError
from src.modules.fulfillment.domain.errors import InvalidCrewMemberError
from src.modules.fulfillment.domain.services.crew_rules import CrewRules
from src.modules.fulfillment.ports.outbound.repositories.crew_repository import CrewFilterDto
from src.modules.fulfillment.ports.outbound.repositories.crew_repository import ICrewRepository
from src.modules.platform.application.services.archive_restore import set_archived
from src.modules.platform.application.services.lookup import found_or_raise
from src.modules.platform.application.services.schedule_recompute_port import ScheduleRecompute
from src.modules.platform.application.services.schedule_recompute_port import (
    recompute_schedule_after_commit,
)
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.exceptions import UserNotFoundError
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.repositories.user_repository import IUserRepository
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork
from src.shared_kernel.domain.services.changelog_service import append_changelog
from src.shared_kernel.domain.services.changelog_service import diff_changes
from src.shared_kernel.domain.services.clock import now_utc
from src.shared_kernel.domain.services.list_order import changed_sort_orders
from src.shared_kernel.domain.services.list_order import place_entry


@dataclass(frozen=True)
class CrewPage:
    total: int
    items: list[CrewResult]


def _not_found(crew_id: int) -> CrewNotFoundError:
    return CrewNotFoundError(f"Crew #{crew_id} not found.")


class GetCrews:
    def __init__(self, crews: ICrewRepository) -> None:
        self._crews = crews

    async def execute(self, filters: CrewFilterDto) -> CrewPage:
        total, items = await self._crews.get_multi(filters)
        return CrewPage(total=total, items=[crew_result(c) for c in items])


class GetCrew:
    def __init__(self, crews: ICrewRepository) -> None:
        self._crews = crews

    async def execute(self, crew_id: int) -> CrewResult:
        return crew_result(
            found_or_raise(
                await self._crews.get_by_id(crew_id),
                CrewNotFoundError,
                f"Crew #{crew_id} not found.",
            )
        )


class SaveCrew:
    """Creates a crew with `crew_id` None, or replaces its fields."""

    def __init__(
        self,
        crews: ICrewRepository,
        users: IUserRepository,
        fabrication_methods: IFabricationMethodQueries,
        inspection_methods: IInspectionMethodQueries,
        *,
        uow: IUnitOfWork,
        recompute_schedule: ScheduleRecompute | None = None,
    ) -> None:
        """`recompute_schedule` runs after the commit, since the engine
        draws the crew's members."""
        self._crews = crews
        self._users = users
        self._fabrication = fabrication_methods
        self._inspection = inspection_methods
        self._uow = uow
        self._recompute = recompute_schedule

    async def execute(self, actor: User, crew_id: int | None, cmd: SaveCrewCommand) -> CrewResult:
        if crew_id is None:
            CrewRules.assert_can_manage(actor, "create", "crews")
        stored = await self._crews.get_by_id(crew_id) if crew_id is not None else None
        members = await self._members(cmd, set(stored.member_ids) if stored else set())
        await self._check_methods(cmd)
        now = now_utc()
        if crew_id is None:
            crew = Crew(
                id=0,
                created=now,
                changed=now,
                changes=append_changelog([], actor.full_name, "Crew created."),
                archived=False,
                name=cmd.name,
                note=cmd.note,
                sort_order=await self._crews.next_sort_order(),
                creator_id=actor.id,
            )
        else:
            crew = found_or_raise(stored, CrewNotFoundError, f"Crew #{crew_id} not found.")
            self._authorize_update(actor, crew, cmd, members)
            entry = diff_changes(_audited(crew), _audited_of(cmd, members))
            crew.changes = append_changelog(crew.changes, actor.full_name, entry)
            crew.changed = now
            crew.name = cmd.name
            crew.note = cmd.note
        crew.members = members
        crew.fabrication_method_ids = sorted(set(cmd.fabrication_method_ids))
        crew.inspection_method_ids = sorted(set(cmd.inspection_method_ids))
        saved = await self._crews.save(crew)
        await self._uow.commit()
        await recompute_schedule_after_commit(
            self._recompute, after="saving a crew; the crew itself is committed."
        )
        log.info(f"Saved crew {saved.name!r}, ID={saved.id}.")
        return crew_result(saved)

    @staticmethod
    def _authorize_update(
        actor: User, crew: Crew, cmd: SaveCrewCommand, members: list[CrewMember]
    ) -> None:
        """Anything beyond the member list needs write:crews; the member list
        alone is open to the crew's leads as well."""
        unchanged = (
            cmd.name == crew.name
            and cmd.note == crew.note
            and sorted(set(cmd.fabrication_method_ids)) == sorted(crew.fabrication_method_ids)
            and sorted(set(cmd.inspection_method_ids)) == sorted(crew.inspection_method_ids)
        )
        if not unchanged:
            CrewRules.assert_can_manage(actor, "update", "crews")
        CrewRules.assert_can_change_members(actor, crew, crew.members, members)

    async def _members(self, cmd: SaveCrewCommand, already: set[int]) -> list[CrewMember]:
        """The submitted members. Only the ones new to the crew must be active
        people, so a crew with a deactivated member can still be saved."""
        members: list[CrewMember] = []
        seen: set[int] = set()
        for member in cmd.members:
            if member.user_id in seen:
                raise InvalidCrewMemberError(f"User #{member.user_id} is listed twice.")
            seen.add(member.user_id)
            user = await self._users.get_by_id(member.user_id)
            if user is None:
                raise UserNotFoundError(f"User #{member.user_id} not found.")
            if user.id not in already:
                CrewRules.assert_valid_member(user)
            members.append(
                CrewMember(member.user_id, member.is_lead, user.full_name, user.is_active)
            )
        return members

    async def _check_methods(self, cmd: SaveCrewCommand) -> None:
        for method_id in set(cmd.fabrication_method_ids):
            if await self._fabrication.get_by_id(method_id) is None:
                raise FabricationMethodNotFoundError(f"Fabrication method #{method_id} not found.")
        for method_id in set(cmd.inspection_method_ids):
            if await self._inspection.get_by_id(method_id) is None:
                raise InspectionMethodNotFoundError(f"Inspection method #{method_id} not found.")


def _audited(crew: Crew) -> dict[str, object]:
    return {
        "name": crew.name,
        "note": crew.note,
        "members": sorted(crew.member_ids),
        "leads": sorted(crew.lead_ids),
        "fabrication_method_ids": sorted(crew.fabrication_method_ids),
        "inspection_method_ids": sorted(crew.inspection_method_ids),
    }


def _audited_of(cmd: SaveCrewCommand, members: list[CrewMember]) -> dict[str, object]:
    return {
        "name": cmd.name,
        "note": cmd.note,
        "members": sorted(m.user_id for m in members),
        "leads": sorted(m.user_id for m in members if m.is_lead),
        "fabrication_method_ids": sorted(set(cmd.fabrication_method_ids)),
        "inspection_method_ids": sorted(set(cmd.inspection_method_ids)),
    }


class SetCrewArchived:
    def __init__(
        self,
        crews: ICrewRepository,
        *,
        uow: IUnitOfWork,
        recompute_schedule: ScheduleRecompute | None = None,
    ) -> None:
        self._crews = crews
        self._uow = uow
        self._recompute = recompute_schedule

    async def execute(self, actor: User, crew_id: int, *, archived: bool) -> CrewResult:
        CrewRules.assert_can_manage(actor, "archive" if archived else "restore", "crews")

        async def _before_save(crew: Crew) -> None:
            crew.changed = now_utc()
            crew.changes = append_changelog(
                crew.changes, actor.full_name, "Crew archived." if archived else "Crew restored."
            )

        saved = await set_archived(
            entity_id=crew_id,
            archived=archived,
            load=self._crews.get_by_id,
            not_found=_not_found,
            save=self._crews.save,
            before_save=_before_save,
        )
        await self._uow.commit()
        await recompute_schedule_after_commit(
            self._recompute, after="archiving or restoring a crew; the change itself is committed."
        )
        log.info(f"{'Archived' if archived else 'Restored'} crew ID={crew_id}.")
        return crew_result(saved)


class PlaceCrew:
    def __init__(self, crews: ICrewRepository, *, uow: IUnitOfWork) -> None:
        self._crews = crews
        self._uow = uow

    async def execute(
        self, actor: User, crew_id: int, *, after_id: int | None, before_id: int | None
    ) -> None:
        CrewRules.assert_can_manage(actor, "place", "crews")
        entries = await self._crews.get_list_order()
        known = {entry.id for entry in entries}
        for wanted in (crew_id, after_id, before_id):
            if wanted is not None and wanted not in known:
                raise _not_found(wanted)
        before = {entry.id: entry.sort_order for entry in entries}
        ordered = place_entry(entries, crew_id, after_id=after_id, before_id=before_id)
        await self._crews.set_sort_orders(changed_sort_orders(before, ordered))
        await self._uow.commit()
