"""
Crews, shifts and the people of the crews. Reading needs a signed-in user
only; the writes check write:crews, or write:crew_capacity for a crew's
lead, in the use cases.
"""

from fastapi import Depends
from fastapi import status
from fastapi.routing import APIRouter

from src.modules.fulfillment.adapters.inbound.api.deps.crews import get_absences_use_case
from src.modules.fulfillment.adapters.inbound.api.deps.crews import get_crew_use_case
from src.modules.fulfillment.adapters.inbound.api.deps.crews import get_crews_use_case
from src.modules.fulfillment.adapters.inbound.api.deps.crews import get_delete_absence_use_case
from src.modules.fulfillment.adapters.inbound.api.deps.crews import (
    get_delete_shift_exception_use_case,
)
from src.modules.fulfillment.adapters.inbound.api.deps.crews import get_people_use_case
from src.modules.fulfillment.adapters.inbound.api.deps.crews import get_place_crew_use_case
from src.modules.fulfillment.adapters.inbound.api.deps.crews import get_place_shift_use_case
from src.modules.fulfillment.adapters.inbound.api.deps.crews import get_save_absence_use_case
from src.modules.fulfillment.adapters.inbound.api.deps.crews import get_save_crew_use_case
from src.modules.fulfillment.adapters.inbound.api.deps.crews import (
    get_save_shift_exception_use_case,
)
from src.modules.fulfillment.adapters.inbound.api.deps.crews import get_save_shift_use_case
from src.modules.fulfillment.adapters.inbound.api.deps.crews import get_set_crew_archived_use_case
from src.modules.fulfillment.adapters.inbound.api.deps.crews import get_set_shift_archived_use_case
from src.modules.fulfillment.adapters.inbound.api.deps.crews import get_set_shift_week_use_case
from src.modules.fulfillment.adapters.inbound.api.deps.crews import get_shift_exceptions_use_case
from src.modules.fulfillment.adapters.inbound.api.deps.crews import get_shift_use_case
from src.modules.fulfillment.adapters.inbound.api.deps.crews import get_shifts_use_case
from src.modules.fulfillment.adapters.inbound.api.deps.crews import (
    get_update_person_planning_use_case,
)
from src.modules.fulfillment.adapters.inbound.api.schemas.crew_schema import AbsenceFilterParams
from src.modules.fulfillment.adapters.inbound.api.schemas.crew_schema import CrewFilterParams
from src.modules.fulfillment.adapters.inbound.api.schemas.crew_schema import CrewResponse
from src.modules.fulfillment.adapters.inbound.api.schemas.crew_schema import CrewSaveRequest
from src.modules.fulfillment.adapters.inbound.api.schemas.crew_schema import PersonAbsenceRequest
from src.modules.fulfillment.adapters.inbound.api.schemas.crew_schema import PersonAbsenceResponse
from src.modules.fulfillment.adapters.inbound.api.schemas.crew_schema import PersonPlanningRequest
from src.modules.fulfillment.adapters.inbound.api.schemas.crew_schema import PersonResponse
from src.modules.fulfillment.adapters.inbound.api.schemas.crew_schema import (
    PersonShiftExceptionRequest,
)
from src.modules.fulfillment.adapters.inbound.api.schemas.crew_schema import (
    PersonShiftExceptionResponse,
)
from src.modules.fulfillment.adapters.inbound.api.schemas.crew_schema import PersonShiftWeekRequest
from src.modules.fulfillment.adapters.inbound.api.schemas.crew_schema import (
    ShiftExceptionFilterParams,
)
from src.modules.fulfillment.adapters.inbound.api.schemas.crew_schema import ShiftFilterParams
from src.modules.fulfillment.adapters.inbound.api.schemas.crew_schema import ShiftResponse
from src.modules.fulfillment.adapters.inbound.api.schemas.crew_schema import ShiftSaveRequest
from src.modules.fulfillment.application.dto.crew_dto import CrewResult
from src.modules.fulfillment.application.dto.crew_dto import PersonAbsenceResult
from src.modules.fulfillment.application.dto.crew_dto import PersonResult
from src.modules.fulfillment.application.dto.crew_dto import PersonShiftExceptionResult
from src.modules.fulfillment.application.dto.crew_dto import SaveCrewCommand
from src.modules.fulfillment.application.dto.crew_dto import SavePersonAbsenceCommand
from src.modules.fulfillment.application.dto.crew_dto import SavePersonShiftExceptionCommand
from src.modules.fulfillment.application.dto.crew_dto import SavePersonShiftWeekCommand
from src.modules.fulfillment.application.dto.crew_dto import SaveShiftCommand
from src.modules.fulfillment.application.dto.crew_dto import ShiftResult
from src.modules.fulfillment.application.dto.crew_dto import UpdatePersonPlanningCommand
from src.modules.fulfillment.application.use_cases.crew.crews import GetCrew
from src.modules.fulfillment.application.use_cases.crew.crews import GetCrews
from src.modules.fulfillment.application.use_cases.crew.crews import PlaceCrew
from src.modules.fulfillment.application.use_cases.crew.crews import SaveCrew
from src.modules.fulfillment.application.use_cases.crew.crews import SetCrewArchived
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
from src.modules.platform.adapters.inbound.api.auth_deps import get_current_active_user
from src.modules.platform.adapters.inbound.api.schemas.list_move_schema import ListPlaceRequest
from src.modules.platform.adapters.inbound.api.schemas.pagination_schema import PageResponse
from src.modules.platform.domain.entities.user import User

crews_router = APIRouter()
shifts_router = APIRouter()
people_router = APIRouter()


# ── Crews ─────────────────────────────────────────────────────────────


@crews_router.get("/", response_model=PageResponse[CrewResponse])
async def read_crews(
    params: CrewFilterParams = Depends(),
    _: User = Depends(get_current_active_user),
    use_case: GetCrews = Depends(get_crews_use_case),
) -> PageResponse[CrewResult]:
    return PageResponse.from_result(await use_case.execute(params.to_dto()), params)


@crews_router.post("/", response_model=CrewResponse, status_code=status.HTTP_201_CREATED)
async def create_crew(
    body: CrewSaveRequest,
    actor: User = Depends(get_current_active_user),
    use_case: SaveCrew = Depends(get_save_crew_use_case),
) -> CrewResult:
    """Needs write:crews."""
    return await use_case.execute(actor, None, SaveCrewCommand(**body.model_dump()))


@crews_router.get("/{crew_id}", response_model=CrewResponse)
async def read_crew(
    crew_id: int,
    _: User = Depends(get_current_active_user),
    use_case: GetCrew = Depends(get_crew_use_case),
) -> CrewResult:
    return await use_case.execute(crew_id)


@crews_router.put("/{crew_id}", response_model=CrewResponse)
async def update_crew(
    crew_id: int,
    body: CrewSaveRequest,
    actor: User = Depends(get_current_active_user),
    use_case: SaveCrew = Depends(get_save_crew_use_case),
) -> CrewResult:
    """Needs write:crews, or write:crew_capacity as a lead of the crew when
    only members who are not leads change."""
    return await use_case.execute(actor, crew_id, SaveCrewCommand(**body.model_dump()))


@crews_router.post("/{crew_id}/archive", response_model=CrewResponse)
async def archive_crew(
    crew_id: int,
    actor: User = Depends(get_current_active_user),
    use_case: SetCrewArchived = Depends(get_set_crew_archived_use_case),
) -> CrewResult:
    return await use_case.execute(actor, crew_id, archived=True)


@crews_router.post("/{crew_id}/restore", response_model=CrewResponse)
async def restore_crew(
    crew_id: int,
    actor: User = Depends(get_current_active_user),
    use_case: SetCrewArchived = Depends(get_set_crew_archived_use_case),
) -> CrewResult:
    return await use_case.execute(actor, crew_id, archived=False)


@crews_router.post("/{crew_id}/place", status_code=status.HTTP_204_NO_CONTENT)
async def place_crew(
    crew_id: int,
    body: ListPlaceRequest,
    actor: User = Depends(get_current_active_user),
    use_case: PlaceCrew = Depends(get_place_crew_use_case),
) -> None:
    """Puts the crew next to another one, as dragging its row does."""
    await use_case.execute(actor, crew_id, after_id=body.after_id, before_id=body.before_id)


# ── Shifts ────────────────────────────────────────────────────────────


@shifts_router.get("/", response_model=PageResponse[ShiftResponse])
async def read_shifts(
    params: ShiftFilterParams = Depends(),
    _: User = Depends(get_current_active_user),
    use_case: GetShifts = Depends(get_shifts_use_case),
) -> PageResponse[ShiftResult]:
    return PageResponse.from_result(await use_case.execute(params.to_dto()), params)


@shifts_router.post("/", response_model=ShiftResponse, status_code=status.HTTP_201_CREATED)
async def create_shift(
    body: ShiftSaveRequest,
    actor: User = Depends(get_current_active_user),
    use_case: SaveShift = Depends(get_save_shift_use_case),
) -> ShiftResult:
    """Needs write:crews."""
    return await use_case.execute(actor, None, SaveShiftCommand(**body.model_dump()))


@shifts_router.get("/{shift_id}", response_model=ShiftResponse)
async def read_shift(
    shift_id: int,
    _: User = Depends(get_current_active_user),
    use_case: GetShift = Depends(get_shift_use_case),
) -> ShiftResult:
    return await use_case.execute(shift_id)


@shifts_router.put("/{shift_id}", response_model=ShiftResponse)
async def update_shift(
    shift_id: int,
    body: ShiftSaveRequest,
    actor: User = Depends(get_current_active_user),
    use_case: SaveShift = Depends(get_save_shift_use_case),
) -> ShiftResult:
    """Needs write:crews."""
    return await use_case.execute(actor, shift_id, SaveShiftCommand(**body.model_dump()))


@shifts_router.post("/{shift_id}/archive", response_model=ShiftResponse)
async def archive_shift(
    shift_id: int,
    actor: User = Depends(get_current_active_user),
    use_case: SetShiftArchived = Depends(get_set_shift_archived_use_case),
) -> ShiftResult:
    return await use_case.execute(actor, shift_id, archived=True)


@shifts_router.post("/{shift_id}/restore", response_model=ShiftResponse)
async def restore_shift(
    shift_id: int,
    actor: User = Depends(get_current_active_user),
    use_case: SetShiftArchived = Depends(get_set_shift_archived_use_case),
) -> ShiftResult:
    return await use_case.execute(actor, shift_id, archived=False)


@shifts_router.post("/{shift_id}/place", status_code=status.HTTP_204_NO_CONTENT)
async def place_shift(
    shift_id: int,
    body: ListPlaceRequest,
    actor: User = Depends(get_current_active_user),
    use_case: PlaceShift = Depends(get_place_shift_use_case),
) -> None:
    await use_case.execute(actor, shift_id, after_id=body.after_id, before_id=body.before_id)


# ── People ────────────────────────────────────────────────────────────


@people_router.get("/", response_model=list[PersonResponse])
async def read_people(
    _: User = Depends(get_current_active_user),
    use_case: GetPeople = Depends(get_people_use_case),
) -> list[PersonResult]:
    """Every member of a crew that is not archived, by name."""
    return await use_case.execute()


@people_router.get("/absences", response_model=list[PersonAbsenceResponse])
async def read_absences(
    params: AbsenceFilterParams = Depends(),
    _: User = Depends(get_current_active_user),
    use_case: GetAbsences = Depends(get_absences_use_case),
) -> list[PersonAbsenceResult]:
    """The absences from `date_from` to `date_to`, both included."""
    return await use_case.execute(params.date_from, params.date_to, params.user_id)


@people_router.delete("/absences/{absence_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_absence(
    absence_id: int,
    actor: User = Depends(get_current_active_user),
    use_case: DeletePersonAbsence = Depends(get_delete_absence_use_case),
) -> None:
    await use_case.execute(actor, absence_id)


@people_router.get("/shift-exceptions", response_model=list[PersonShiftExceptionResponse])
async def read_shift_exceptions(
    params: ShiftExceptionFilterParams = Depends(),
    _: User = Depends(get_current_active_user),
    use_case: GetShiftExceptions = Depends(get_shift_exceptions_use_case),
) -> list[PersonShiftExceptionResult]:
    """The shift exceptions from `date_from` to `date_to`, both included."""
    return await use_case.execute(params.date_from, params.date_to, params.user_id)


@people_router.delete("/shift-exceptions/{exception_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_shift_exception(
    exception_id: int,
    actor: User = Depends(get_current_active_user),
    use_case: DeletePersonShiftException = Depends(get_delete_shift_exception_use_case),
) -> None:
    await use_case.execute(actor, exception_id)


@people_router.put("/{user_id}", response_model=PersonResponse)
async def update_person(
    user_id: int,
    body: PersonPlanningRequest,
    actor: User = Depends(get_current_active_user),
    use_case: UpdatePersonPlanning = Depends(get_update_person_planning_use_case),
) -> PersonResult:
    """The default shift needs write:crews or a lead of the person's crew;
    the daily maximum and the plannable share need write:crews."""
    return await use_case.execute(actor, user_id, UpdatePersonPlanningCommand(**body.model_dump()))


@people_router.put("/{user_id}/absences", response_model=PersonAbsenceResponse)
async def save_absence(
    user_id: int,
    body: PersonAbsenceRequest,
    actor: User = Depends(get_current_active_user),
    use_case: SavePersonAbsence = Depends(get_save_absence_use_case),
) -> PersonAbsenceResult:
    """Enters the absence on its day, or changes the one already there."""
    return await use_case.execute(actor, user_id, SavePersonAbsenceCommand(**body.model_dump()))


@people_router.put("/{user_id}/shift-exceptions", response_model=PersonShiftExceptionResponse)
async def save_shift_exception(
    user_id: int,
    body: PersonShiftExceptionRequest,
    actor: User = Depends(get_current_active_user),
    use_case: SavePersonShiftException = Depends(get_save_shift_exception_use_case),
) -> PersonShiftExceptionResult:
    """Enters the shift exception on its day, or changes the one already
    there. Extra minutes alone need a day on which the person has a shift."""
    return await use_case.execute(
        actor, user_id, SavePersonShiftExceptionCommand(**body.model_dump())
    )


@people_router.put(
    "/{user_id}/shift-exceptions/week", response_model=list[PersonShiftExceptionResponse]
)
async def set_shift_week(
    user_id: int,
    body: PersonShiftWeekRequest,
    actor: User = Depends(get_current_active_user),
    use_case: SetPersonShiftWeek = Depends(get_set_shift_week_use_case),
) -> list[PersonShiftExceptionResult]:
    """Sets the shift on every day of the week on which it has hours and
    keeps the extra minutes there; answers the week's exceptions."""
    return await use_case.execute(actor, user_id, SavePersonShiftWeekCommand(**body.model_dump()))
