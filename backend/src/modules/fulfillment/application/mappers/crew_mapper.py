"""Converts crews, shifts, people and machine planning to their results."""

from src.modules.fulfillment.application.dto.crew_dto import CrewMemberResult
from src.modules.fulfillment.application.dto.crew_dto import CrewResult
from src.modules.fulfillment.application.dto.crew_dto import MachinePlanningResult
from src.modules.fulfillment.application.dto.crew_dto import PersonAbsenceResult
from src.modules.fulfillment.application.dto.crew_dto import PersonShiftExceptionResult
from src.modules.fulfillment.application.dto.crew_dto import ShiftResult
from src.modules.fulfillment.application.mappers.machine_calendar_mapper import weekly_hours_to_dto
from src.modules.fulfillment.domain.entities.crew import Crew
from src.modules.fulfillment.domain.entities.machine_planning import MachinePlanning
from src.modules.fulfillment.domain.entities.person_planning import PersonAbsence
from src.modules.fulfillment.domain.entities.person_planning import PersonShiftException
from src.modules.fulfillment.domain.entities.shift import Shift
from src.modules.fulfillment.domain.value_objects.work_interval import day_intervals


def crew_result(crew: Crew) -> CrewResult:
    return CrewResult(
        id=crew.id,
        public_id=crew.public_id,
        created=crew.created,
        changed=crew.changed,
        archived=crew.archived,
        name=crew.name,
        note=crew.note,
        members=[
            CrewMemberResult(
                user_id=m.user_id,
                full_name=m.full_name,
                is_lead=m.is_lead,
                is_active=m.is_active,
            )
            for m in crew.members
        ],
        fabrication_method_ids=crew.fabrication_method_ids,
        inspection_method_ids=crew.inspection_method_ids,
        creator_id=crew.creator_id,
        creator_full_name=crew.creator_full_name,
        changed_by_id=crew.changed_by_id,
        changed_by_full_name=crew.changed_by_full_name,
        changes=crew.changes,
    )


def shift_result(shift: Shift) -> ShiftResult:
    return ShiftResult(
        id=shift.id,
        public_id=shift.public_id,
        created=shift.created,
        changed=shift.changed,
        archived=shift.archived,
        name=shift.name,
        note=shift.note,
        weekly_hours=weekly_hours_to_dto(shift.weekly_hours),
        weekly_minutes=sum(
            i.minutes for hours in shift.weekly_hours.values() for i in day_intervals(hours)
        ),
        creator_id=shift.creator_id,
        creator_full_name=shift.creator_full_name,
        changed_by_id=shift.changed_by_id,
        changed_by_full_name=shift.changed_by_full_name,
        changes=shift.changes,
    )


def absence_result(absence: PersonAbsence) -> PersonAbsenceResult:
    return PersonAbsenceResult(
        id=absence.id,
        public_id=absence.public_id,
        user_id=absence.user_id,
        absence_date=absence.absence_date,
        minutes=absence.minutes,
        entered_by_id=absence.entered_by_id,
        entered_by_full_name=absence.entered_by_full_name,
        created=absence.created,
    )


def shift_exception_result(exception: PersonShiftException) -> PersonShiftExceptionResult:
    return PersonShiftExceptionResult(
        id=exception.id,
        public_id=exception.public_id,
        user_id=exception.user_id,
        exception_date=exception.exception_date,
        shift_id=exception.shift_id,
        extra_minutes=exception.extra_minutes,
        entered_by_id=exception.entered_by_id,
        entered_by_full_name=exception.entered_by_full_name,
        created=exception.created,
    )


def machine_planning_result(planning: MachinePlanning) -> MachinePlanningResult:
    return MachinePlanningResult(
        machine_id=planning.machine_id,
        tending_load=planning.tending_load,
        default_unattended_share=planning.default_unattended_share,
        plannable_share=planning.plannable_share,
        unattended_weekly_hours=weekly_hours_to_dto(planning.unattended_weekly_hours),
        changed=planning.changed,
    )
