"""
What planning knows about the people of the crews: the list of every
member of a crew with their default shift, daily maximum and plannable
share, the change of those, and the absences per day. The default shift
and the absences of a person are open to the leads of the person's crews;
the daily maximum and the plannable share need write:crews.
"""

from datetime import date

from src.modules.fulfillment.application.dto.crew_dto import PersonAbsenceResult
from src.modules.fulfillment.application.dto.crew_dto import PersonResult
from src.modules.fulfillment.application.dto.crew_dto import SavePersonAbsenceCommand
from src.modules.fulfillment.application.dto.crew_dto import UpdatePersonPlanningCommand
from src.modules.fulfillment.application.mappers.crew_mapper import absence_result
from src.modules.fulfillment.domain.entities.crew import Crew
from src.modules.fulfillment.domain.entities.person_planning import PersonAbsence
from src.modules.fulfillment.domain.entities.person_planning import PersonPlanning
from src.modules.fulfillment.domain.errors import InvalidCrewMemberError
from src.modules.fulfillment.domain.errors import PersonAbsenceNotFoundError
from src.modules.fulfillment.domain.errors import ShiftNotFoundError
from src.modules.fulfillment.domain.services.crew_rules import CrewRules
from src.modules.fulfillment.ports.outbound.repositories.crew_repository import ICrewRepository
from src.modules.fulfillment.ports.outbound.repositories.crew_repository import IShiftRepository
from src.modules.fulfillment.ports.outbound.repositories.person_planning_repository import (
    IPersonPlanningRepository,
)
from src.modules.platform.application.services.lookup import found_or_raise
from src.modules.platform.domain.entities.user import User
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork
from src.shared_kernel.domain.services.clock import now_utc


def people_of(crews: list[Crew], plannings: list[PersonPlanning]) -> list[PersonResult]:
    """Every member of the crews once, by name, with their planning row or
    the defaults."""
    by_user = {p.user_id: p for p in plannings}
    names: dict[int, str] = {}
    crew_ids: dict[int, list[int]] = {}
    lead_of: dict[int, list[int]] = {}
    for crew in crews:
        for member in crew.members:
            names[member.user_id] = member.full_name
            crew_ids.setdefault(member.user_id, []).append(crew.id)
            if member.is_lead:
                lead_of.setdefault(member.user_id, []).append(crew.id)
    people = []
    for user_id, name in names.items():
        planning = by_user.get(user_id) or PersonPlanning.default_for(user_id)
        people.append(
            PersonResult(
                user_id=user_id,
                full_name=name,
                crew_ids=crew_ids[user_id],
                lead_of_crew_ids=lead_of.get(user_id, []),
                default_shift_id=planning.default_shift_id,
                max_daily_minutes=planning.max_daily_minutes,
                plannable_share=planning.plannable_share,
            )
        )
    return sorted(people, key=lambda p: (p.full_name.casefold(), p.user_id))


class GetPeople:
    def __init__(self, crews: ICrewRepository, people: IPersonPlanningRepository) -> None:
        self._crews = crews
        self._people = people

    async def execute(self) -> list[PersonResult]:
        crews = await self._crews.get_all()
        user_ids = sorted({m.user_id for crew in crews for m in crew.members})
        return people_of(crews, await self._people.get_people_by_user_ids(user_ids))


class _PersonWrite:
    def __init__(
        self,
        crews: ICrewRepository,
        people: IPersonPlanningRepository,
        *,
        uow: IUnitOfWork,
    ) -> None:
        self._crews = crews
        self._people = people
        self._uow = uow

    async def _crews_of(self, user_id: int) -> list[Crew]:
        crews = [c for c in await self._crews.get_all() if user_id in c.member_ids]
        if not crews:
            raise InvalidCrewMemberError(f"User #{user_id} is not a member of any crew.")
        return crews


class UpdatePersonPlanning(_PersonWrite):
    def __init__(
        self,
        crews: ICrewRepository,
        people: IPersonPlanningRepository,
        shifts: IShiftRepository,
        *,
        uow: IUnitOfWork,
    ) -> None:
        super().__init__(crews, people, uow=uow)
        self._shifts = shifts

    async def execute(
        self, actor: User, user_id: int, cmd: UpdatePersonPlanningCommand
    ) -> PersonResult:
        crews = await self._crews_of(user_id)
        [current] = await self._people.get_people_by_user_ids([user_id]) or [
            PersonPlanning.default_for(user_id)
        ]
        if cmd.default_shift_id != current.default_shift_id:
            CrewRules.assert_can_change_presence(actor, crews, user_id)
            if cmd.default_shift_id is not None:
                found_or_raise(
                    await self._shifts.get_by_id(cmd.default_shift_id),
                    ShiftNotFoundError,
                    f"Shift #{cmd.default_shift_id} not found.",
                )
        if (
            cmd.max_daily_minutes != current.max_daily_minutes
            or cmd.plannable_share != current.plannable_share
        ):
            CrewRules.assert_can_change_planning_figures(actor)
        CrewRules.assert_valid_share(cmd.plannable_share, "plannable share")
        CrewRules.assert_valid_day_minutes(cmd.max_daily_minutes, "daily maximum")
        current.default_shift_id = cmd.default_shift_id
        current.max_daily_minutes = cmd.max_daily_minutes
        current.plannable_share = cmd.plannable_share
        current.changed = now_utc()
        current.changed_by_id = actor.id
        saved = await self._people.save_person(current)
        await self._uow.commit()
        log.info(f"Updated the planning of user ID={user_id}.")
        [person] = [p for p in people_of(crews, [saved]) if p.user_id == user_id]
        return person


class GetAbsences:
    def __init__(self, people: IPersonPlanningRepository) -> None:
        self._people = people

    async def execute(
        self, date_from: date, date_to: date, user_id: int | None
    ) -> list[PersonAbsenceResult]:
        user_ids = None if user_id is None else [user_id]
        return [
            absence_result(a) for a in await self._people.get_absences(user_ids, date_from, date_to)
        ]


class SavePersonAbsence(_PersonWrite):
    """Enters a person's absence on a day, or changes the one already there,
    so a day holds one absence at most."""

    async def execute(
        self, actor: User, user_id: int, cmd: SavePersonAbsenceCommand
    ) -> PersonAbsenceResult:
        CrewRules.assert_can_change_presence(actor, await self._crews_of(user_id), user_id)
        CrewRules.assert_valid_day_minutes(cmd.minutes, "absent minutes")
        absence = await self._people.get_absence_on(user_id, cmd.absence_date) or PersonAbsence(
            id=0,
            user_id=user_id,
            absence_date=cmd.absence_date,
            minutes=cmd.minutes,
            entered_by_id=actor.id,
            created=now_utc(),
        )
        absence.minutes = cmd.minutes
        saved = await self._people.save_absence(absence)
        await self._uow.commit()
        return absence_result(saved)


class DeletePersonAbsence(_PersonWrite):
    async def execute(self, actor: User, absence_id: int) -> None:
        absence = found_or_raise(
            await self._people.get_absence_by_id(absence_id),
            PersonAbsenceNotFoundError,
            f"Absence #{absence_id} not found.",
        )
        CrewRules.assert_can_change_presence(
            actor, await self._crews_of(absence.user_id), absence.user_id
        )
        await self._people.delete_absence(absence)
        await self._uow.commit()
