"""Use case factories: crews, shifts, people and machine planning."""

from fastapi import Depends

from src.modules.catalogue.adapters.inbound.api.deps.repositories import get_fabrication_method_repo
from src.modules.catalogue.adapters.inbound.api.deps.repositories import get_inspection_method_repo
from src.modules.catalogue.ports.outbound.catalogue_queries import IFabricationMethodQueries
from src.modules.catalogue.ports.outbound.catalogue_queries import IInspectionMethodQueries
from src.modules.fulfillment.adapters.inbound.api.deps.production import (
    get_recompute_machine_schedule_use_case,
)
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import get_crew_repo
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import (
    get_fulfillment_settings_repo,
)
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import get_machine_calendar_repo
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import get_person_planning_repo
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import (
    get_production_machine_repo,
)
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import get_shift_repo
from src.modules.fulfillment.application.services.schedule_recompute_helpers import PeopleRecompute
from src.modules.fulfillment.application.use_cases.crew.crews import GetCrew
from src.modules.fulfillment.application.use_cases.crew.crews import GetCrews
from src.modules.fulfillment.application.use_cases.crew.crews import PlaceCrew
from src.modules.fulfillment.application.use_cases.crew.crews import SaveCrew
from src.modules.fulfillment.application.use_cases.crew.crews import SetCrewArchived
from src.modules.fulfillment.application.use_cases.crew.machine_planning import GetMachinePlanning
from src.modules.fulfillment.application.use_cases.crew.machine_planning import SetMachinePlanning
from src.modules.fulfillment.application.use_cases.crew.people import DeletePersonAbsence
from src.modules.fulfillment.application.use_cases.crew.people import DeletePersonShiftException
from src.modules.fulfillment.application.use_cases.crew.people import GetAbsences
from src.modules.fulfillment.application.use_cases.crew.people import GetPeople
from src.modules.fulfillment.application.use_cases.crew.people import GetShiftExceptions
from src.modules.fulfillment.application.use_cases.crew.people import SavePersonAbsence
from src.modules.fulfillment.application.use_cases.crew.people import SavePersonShiftException
from src.modules.fulfillment.application.use_cases.crew.people import SetPersonShiftWeek
from src.modules.fulfillment.application.use_cases.crew.people import UpdatePersonPlanning
from src.modules.fulfillment.application.use_cases.crew.shifts import GetShift
from src.modules.fulfillment.application.use_cases.crew.shifts import GetShifts
from src.modules.fulfillment.application.use_cases.crew.shifts import PlaceShift
from src.modules.fulfillment.application.use_cases.crew.shifts import SaveShift
from src.modules.fulfillment.application.use_cases.crew.shifts import SetShiftArchived
from src.modules.fulfillment.application.use_cases.production_schedule.recompute_machine_schedule import (
    RecomputeMachineSchedule,
)
from src.modules.fulfillment.ports.outbound.fulfillment_settings_repository import (
    IFulfillmentSettingsRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.crew_repository import ICrewRepository
from src.modules.fulfillment.ports.outbound.repositories.crew_repository import IShiftRepository
from src.modules.fulfillment.ports.outbound.repositories.machine_calendar_repository import (
    IMachineCalendarRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.person_planning_repository import (
    IPersonPlanningRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_machine_repository import (
    IProductionMachineRepository,
)
from src.modules.platform.adapters.inbound.api.deps.database import get_unit_of_work
from src.modules.platform.adapters.inbound.api.deps.repositories import get_user_repo
from src.modules.platform.ports.outbound.repositories.user_repository import IUserRepository
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork


def get_people_recompute(
    recompute: RecomputeMachineSchedule = Depends(get_recompute_machine_schedule_use_case),
    settings: IFulfillmentSettingsRepository = Depends(get_fulfillment_settings_repo),
) -> PeopleRecompute:
    """The recompute the writes of crews, shifts, people and the machines'
    planning request: only in the experimental scheduler mode, since only
    the engine reads them."""
    return PeopleRecompute(recompute, settings)


def get_crews_use_case(crews: ICrewRepository = Depends(get_crew_repo)) -> GetCrews:
    return GetCrews(crews)


def get_crew_use_case(crews: ICrewRepository = Depends(get_crew_repo)) -> GetCrew:
    return GetCrew(crews)


def get_save_crew_use_case(
    crews: ICrewRepository = Depends(get_crew_repo),
    users: IUserRepository = Depends(get_user_repo),
    fabrication: IFabricationMethodQueries = Depends(get_fabrication_method_repo),
    inspection: IInspectionMethodQueries = Depends(get_inspection_method_repo),
    uow: IUnitOfWork = Depends(get_unit_of_work),
    recompute: PeopleRecompute = Depends(get_people_recompute),
) -> SaveCrew:
    return SaveCrew(crews, users, fabrication, inspection, uow=uow, recompute_schedule=recompute)


def get_set_crew_archived_use_case(
    crews: ICrewRepository = Depends(get_crew_repo),
    uow: IUnitOfWork = Depends(get_unit_of_work),
    recompute: PeopleRecompute = Depends(get_people_recompute),
) -> SetCrewArchived:
    return SetCrewArchived(crews, uow=uow, recompute_schedule=recompute)


def get_place_crew_use_case(
    crews: ICrewRepository = Depends(get_crew_repo),
    uow: IUnitOfWork = Depends(get_unit_of_work),
) -> PlaceCrew:
    return PlaceCrew(crews, uow=uow)


def get_shifts_use_case(shifts: IShiftRepository = Depends(get_shift_repo)) -> GetShifts:
    return GetShifts(shifts)


def get_shift_use_case(shifts: IShiftRepository = Depends(get_shift_repo)) -> GetShift:
    return GetShift(shifts)


def get_save_shift_use_case(
    shifts: IShiftRepository = Depends(get_shift_repo),
    uow: IUnitOfWork = Depends(get_unit_of_work),
    recompute: PeopleRecompute = Depends(get_people_recompute),
) -> SaveShift:
    return SaveShift(shifts, uow=uow, recompute_schedule=recompute)


def get_set_shift_archived_use_case(
    shifts: IShiftRepository = Depends(get_shift_repo),
    uow: IUnitOfWork = Depends(get_unit_of_work),
    recompute: PeopleRecompute = Depends(get_people_recompute),
) -> SetShiftArchived:
    return SetShiftArchived(shifts, uow=uow, recompute_schedule=recompute)


def get_place_shift_use_case(
    shifts: IShiftRepository = Depends(get_shift_repo),
    uow: IUnitOfWork = Depends(get_unit_of_work),
) -> PlaceShift:
    return PlaceShift(shifts, uow=uow)


def get_people_use_case(
    crews: ICrewRepository = Depends(get_crew_repo),
    people: IPersonPlanningRepository = Depends(get_person_planning_repo),
) -> GetPeople:
    return GetPeople(crews, people)


def get_update_person_planning_use_case(
    crews: ICrewRepository = Depends(get_crew_repo),
    people: IPersonPlanningRepository = Depends(get_person_planning_repo),
    shifts: IShiftRepository = Depends(get_shift_repo),
    uow: IUnitOfWork = Depends(get_unit_of_work),
    recompute: PeopleRecompute = Depends(get_people_recompute),
) -> UpdatePersonPlanning:
    return UpdatePersonPlanning(crews, people, shifts, uow=uow, recompute_schedule=recompute)


def get_absences_use_case(
    people: IPersonPlanningRepository = Depends(get_person_planning_repo),
) -> GetAbsences:
    return GetAbsences(people)


def get_save_absence_use_case(
    crews: ICrewRepository = Depends(get_crew_repo),
    people: IPersonPlanningRepository = Depends(get_person_planning_repo),
    uow: IUnitOfWork = Depends(get_unit_of_work),
    recompute: PeopleRecompute = Depends(get_people_recompute),
) -> SavePersonAbsence:
    return SavePersonAbsence(crews, people, uow=uow, recompute_schedule=recompute)


def get_delete_absence_use_case(
    crews: ICrewRepository = Depends(get_crew_repo),
    people: IPersonPlanningRepository = Depends(get_person_planning_repo),
    uow: IUnitOfWork = Depends(get_unit_of_work),
    recompute: PeopleRecompute = Depends(get_people_recompute),
) -> DeletePersonAbsence:
    return DeletePersonAbsence(crews, people, uow=uow, recompute_schedule=recompute)


def get_shift_exceptions_use_case(
    people: IPersonPlanningRepository = Depends(get_person_planning_repo),
) -> GetShiftExceptions:
    return GetShiftExceptions(people)


def get_save_shift_exception_use_case(
    crews: ICrewRepository = Depends(get_crew_repo),
    people: IPersonPlanningRepository = Depends(get_person_planning_repo),
    shifts: IShiftRepository = Depends(get_shift_repo),
    calendars: IMachineCalendarRepository = Depends(get_machine_calendar_repo),
    uow: IUnitOfWork = Depends(get_unit_of_work),
    recompute: PeopleRecompute = Depends(get_people_recompute),
) -> SavePersonShiftException:
    return SavePersonShiftException(
        crews, people, shifts, calendars, uow=uow, recompute_schedule=recompute
    )


def get_set_shift_week_use_case(
    crews: ICrewRepository = Depends(get_crew_repo),
    people: IPersonPlanningRepository = Depends(get_person_planning_repo),
    shifts: IShiftRepository = Depends(get_shift_repo),
    calendars: IMachineCalendarRepository = Depends(get_machine_calendar_repo),
    uow: IUnitOfWork = Depends(get_unit_of_work),
    recompute: PeopleRecompute = Depends(get_people_recompute),
) -> SetPersonShiftWeek:
    return SetPersonShiftWeek(
        crews, people, shifts, calendars, uow=uow, recompute_schedule=recompute
    )


def get_delete_shift_exception_use_case(
    crews: ICrewRepository = Depends(get_crew_repo),
    people: IPersonPlanningRepository = Depends(get_person_planning_repo),
    uow: IUnitOfWork = Depends(get_unit_of_work),
    recompute: PeopleRecompute = Depends(get_people_recompute),
) -> DeletePersonShiftException:
    return DeletePersonShiftException(crews, people, uow=uow, recompute_schedule=recompute)


def get_machine_planning_use_case(
    machines: IProductionMachineRepository = Depends(get_production_machine_repo),
    planning: IPersonPlanningRepository = Depends(get_person_planning_repo),
) -> GetMachinePlanning:
    return GetMachinePlanning(machines, planning)


def get_set_machine_planning_use_case(
    machines: IProductionMachineRepository = Depends(get_production_machine_repo),
    planning: IPersonPlanningRepository = Depends(get_person_planning_repo),
    uow: IUnitOfWork = Depends(get_unit_of_work),
    recompute: PeopleRecompute = Depends(get_people_recompute),
) -> SetMachinePlanning:
    return SetMachinePlanning(machines, planning, uow=uow, recompute_schedule=recompute)
