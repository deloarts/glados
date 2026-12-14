"""
Lists, creates, changes, archives, restores and places shifts. A shift's
weekly hours follow the rules of a machine calendar. Only write:crews may
change shifts; an archived shift stays the default shift of whoever has it
until a lead picks another.
"""

from dataclasses import dataclass

from src.modules.fulfillment.application.dto.crew_dto import SaveShiftCommand
from src.modules.fulfillment.application.dto.crew_dto import ShiftResult
from src.modules.fulfillment.application.mappers.crew_mapper import shift_result
from src.modules.fulfillment.application.mappers.machine_calendar_mapper import (
    weekly_hours_from_dto,
)
from src.modules.fulfillment.domain.entities.shift import Shift
from src.modules.fulfillment.domain.errors import ShiftNotFoundError
from src.modules.fulfillment.domain.services.crew_rules import CrewRules
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import (
    validate_weekly_hours,
)
from src.modules.fulfillment.ports.outbound.repositories.crew_repository import IShiftRepository
from src.modules.fulfillment.ports.outbound.repositories.crew_repository import ShiftFilterDto
from src.modules.platform.application.services.archive_restore import set_archived
from src.modules.platform.application.services.lookup import found_or_raise
from src.modules.platform.application.services.schedule_recompute_port import ScheduleRecompute
from src.modules.platform.application.services.schedule_recompute_port import (
    recompute_schedule_after_commit,
)
from src.modules.platform.domain.entities.user import User
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork
from src.shared_kernel.domain.services.changelog_service import append_changelog
from src.shared_kernel.domain.services.changelog_service import diff_changes
from src.shared_kernel.domain.services.clock import now_utc
from src.shared_kernel.domain.services.list_order import changed_sort_orders
from src.shared_kernel.domain.services.list_order import place_entry


@dataclass(frozen=True)
class ShiftPage:
    total: int
    items: list[ShiftResult]


def _not_found(shift_id: int) -> ShiftNotFoundError:
    return ShiftNotFoundError(f"Shift #{shift_id} not found.")


class GetShifts:
    def __init__(self, shifts: IShiftRepository) -> None:
        self._shifts = shifts

    async def execute(self, filters: ShiftFilterDto) -> ShiftPage:
        total, items = await self._shifts.get_multi(filters)
        return ShiftPage(total=total, items=[shift_result(s) for s in items])


class GetShift:
    def __init__(self, shifts: IShiftRepository) -> None:
        self._shifts = shifts

    async def execute(self, shift_id: int) -> ShiftResult:
        shift = found_or_raise(
            await self._shifts.get_by_id(shift_id),
            ShiftNotFoundError,
            f"Shift #{shift_id} not found.",
        )
        return shift_result(shift)


class SaveShift:
    """Creates a shift with `shift_id` None, or replaces its fields."""

    def __init__(
        self,
        shifts: IShiftRepository,
        *,
        uow: IUnitOfWork,
        recompute_schedule: ScheduleRecompute | None = None,
    ) -> None:
        """`recompute_schedule` runs after the commit, since the engine
        reads the people's shifts; the app wires one that runs only in the
        experimental mode."""
        self._shifts = shifts
        self._uow = uow
        self._recompute = recompute_schedule

    async def execute(
        self, actor: User, shift_id: int | None, cmd: SaveShiftCommand
    ) -> ShiftResult:
        CrewRules.assert_can_manage(actor, "create" if shift_id is None else "update", "shifts")
        weekly = weekly_hours_from_dto(cmd.weekly_hours)
        validate_weekly_hours(weekly)
        now = now_utc()
        if shift_id is None:
            shift = Shift(
                id=0,
                created=now,
                changed=now,
                changes=append_changelog([], actor.full_name, "Shift created."),
                archived=False,
                name=cmd.name,
                weekly_hours=weekly,
                note=cmd.note,
                creator_id=actor.id,
                sort_order=await self._shifts.next_sort_order(),
            )
        else:
            shift = found_or_raise(
                await self._shifts.get_by_id(shift_id),
                ShiftNotFoundError,
                f"Shift #{shift_id} not found.",
            )
            entry = diff_changes(
                {
                    "name": shift.name,
                    "note": shift.note,
                    "weekly_hours": shift_result(shift).weekly_hours,
                },
                {"name": cmd.name, "note": cmd.note, "weekly_hours": cmd.weekly_hours},
            )
            shift.changes = append_changelog(shift.changes, actor.full_name, entry)
            shift.changed = now
            shift.name = cmd.name
            shift.note = cmd.note
            shift.weekly_hours = weekly
        saved = await self._shifts.save(shift)
        await self._uow.commit()
        await recompute_schedule_after_commit(
            self._recompute, after="saving a shift; the shift itself is committed."
        )
        log.info(f"Saved shift {saved.name!r}, ID={saved.id}.")
        return shift_result(saved)


class SetShiftArchived:
    def __init__(
        self,
        shifts: IShiftRepository,
        *,
        uow: IUnitOfWork,
        recompute_schedule: ScheduleRecompute | None = None,
    ) -> None:
        self._shifts = shifts
        self._uow = uow
        self._recompute = recompute_schedule

    async def execute(self, actor: User, shift_id: int, *, archived: bool) -> ShiftResult:
        CrewRules.assert_can_manage(actor, "archive" if archived else "restore", "shifts")

        async def _before_save(shift: Shift) -> None:
            shift.changed = now_utc()
            shift.changes = append_changelog(
                shift.changes, actor.full_name, "Shift archived." if archived else "Shift restored."
            )

        saved = await set_archived(
            entity_id=shift_id,
            archived=archived,
            load=self._shifts.get_by_id,
            not_found=_not_found,
            save=self._shifts.save,
            before_save=_before_save,
        )
        await self._uow.commit()
        await recompute_schedule_after_commit(
            self._recompute,
            after="archiving or restoring a shift; the change itself is committed.",
        )
        return shift_result(saved)


class PlaceShift:
    def __init__(self, shifts: IShiftRepository, *, uow: IUnitOfWork) -> None:
        self._shifts = shifts
        self._uow = uow

    async def execute(
        self, actor: User, shift_id: int, *, after_id: int | None, before_id: int | None
    ) -> None:
        CrewRules.assert_can_manage(actor, "place", "shifts")
        entries = await self._shifts.get_list_order()
        known = {entry.id for entry in entries}
        for wanted in (shift_id, after_id, before_id):
            if wanted is not None and wanted not in known:
                raise _not_found(wanted)
        before = {entry.id: entry.sort_order for entry in entries}
        ordered = place_entry(entries, shift_id, after_id=after_id, before_id=before_id)
        await self._shifts.set_sort_orders(changed_sort_orders(before, ordered))
        await self._uow.commit()
