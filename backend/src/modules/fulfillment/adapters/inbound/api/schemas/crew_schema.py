"""
HTTP schemas for crews, shifts, people and machine planning. Shares are
percentages from 0 to 100; minutes lie within a day.
"""

from datetime import date
from datetime import datetime

from fastapi import Query
from pydantic import BaseModel
from pydantic import Field

from src.modules.fulfillment.adapters.inbound.api.schemas.production_machine_schema import (
    WorkIntervalSchema,
)
from src.modules.fulfillment.domain.value_objects.work_interval import MINUTES_PER_DAY
from src.modules.fulfillment.ports.outbound.repositories.crew_repository import CrewFilterDto
from src.modules.fulfillment.ports.outbound.repositories.crew_repository import ShiftFilterDto
from src.modules.platform.adapters.inbound.api.schemas.base import EntityResponse
from src.modules.platform.adapters.inbound.api.schemas.base import ResponseModel
from src.modules.platform.adapters.inbound.api.schemas.pagination_schema import PageParams

# ── Crews ─────────────────────────────────────────────────────────────


class CrewMemberSchema(BaseModel):
    user_id: int = Field(..., gt=0)
    is_lead: bool = False


class CrewSaveRequest(BaseModel):
    """The whole crew; every field replaces the stored one."""

    name: str = Field(..., min_length=1)
    note: str | None = None
    members: list[CrewMemberSchema] = Field(default_factory=list)
    fabrication_method_ids: list[int] = Field(default_factory=list)
    inspection_method_ids: list[int] = Field(default_factory=list)


class CrewMemberResponse(ResponseModel):
    user_id: int
    full_name: str
    is_lead: bool
    is_active: bool


class CrewResponse(EntityResponse):
    created: datetime
    changed: datetime | None
    archived: bool
    name: str
    note: str | None
    members: list[CrewMemberResponse]
    fabrication_method_ids: list[int]
    inspection_method_ids: list[int]
    creator_id: int
    creator_full_name: str
    changed_by_id: int | None
    changed_by_full_name: str | None
    changes: list[str]


class CrewFilterParams(PageParams):
    search: str | None = Query(default=None)
    member_id: int | None = Query(default=None)
    include_archived: bool = Query(default=False)

    def to_dto(self) -> CrewFilterDto:
        return CrewFilterDto(**self.model_dump())


# ── Shifts ────────────────────────────────────────────────────────────


class ShiftSaveRequest(BaseModel):
    name: str = Field(..., min_length=1)
    note: str | None = None
    # weekday (0=Monday..6=Sunday) -> working intervals that day, none = off
    weekly_hours: dict[int, list[WorkIntervalSchema]]


class ShiftResponse(EntityResponse):
    created: datetime
    changed: datetime | None
    archived: bool
    name: str
    note: str | None
    weekly_hours: dict[int, list[WorkIntervalSchema]]
    weekly_minutes: int
    creator_id: int
    creator_full_name: str
    changed_by_id: int | None
    changed_by_full_name: str | None
    changes: list[str]


class ShiftFilterParams(PageParams):
    search: str | None = Query(default=None)
    include_archived: bool = Query(default=False)

    def to_dto(self) -> ShiftFilterDto:
        return ShiftFilterDto(**self.model_dump())


# ── People ────────────────────────────────────────────────────────────


class PersonPlanningRequest(BaseModel):
    """A person's whole planning row. A lead may change the default shift
    only, so the other two must come back as they were read."""

    default_shift_id: int | None = Field(default=None, gt=0)
    max_daily_minutes: int | None = Field(default=None, gt=0, le=MINUTES_PER_DAY)
    plannable_share: float = Field(..., ge=0, le=100)


class PersonResponse(ResponseModel):
    user_id: int
    full_name: str
    crew_ids: list[int]
    lead_of_crew_ids: list[int]
    default_shift_id: int | None
    max_daily_minutes: int | None
    plannable_share: float


class PersonAbsenceRequest(BaseModel):
    absence_date: date
    # Minutes absent that day; none is the whole day.
    minutes: int | None = Field(default=None, gt=0, le=MINUTES_PER_DAY)


class PersonAbsenceResponse(EntityResponse):
    user_id: int
    absence_date: date
    minutes: int | None
    entered_by_id: int
    entered_by_full_name: str
    created: datetime


class AbsenceFilterParams(BaseModel):
    date_from: date = Query(...)
    date_to: date = Query(...)
    user_id: int | None = Query(default=None)


class PersonShiftExceptionRequest(BaseModel):
    exception_date: date
    # The shift worked that day; none keeps the default shift.
    shift_id: int | None = Field(default=None, gt=0)
    # Minutes on top of the day's shift, added at its end; none adds nothing.
    extra_minutes: int | None = Field(default=None, gt=0, le=MINUTES_PER_DAY)


class PersonShiftWeekRequest(BaseModel):
    # Any day of the ISO week the shift is set for.
    week_date: date
    shift_id: int = Field(..., gt=0)


class PersonShiftExceptionResponse(EntityResponse):
    user_id: int
    exception_date: date
    shift_id: int | None
    extra_minutes: int | None
    entered_by_id: int
    entered_by_full_name: str
    created: datetime


class ShiftExceptionFilterParams(BaseModel):
    date_from: date = Query(...)
    date_to: date = Query(...)
    user_id: int | None = Query(default=None)


# ── Machines ──────────────────────────────────────────────────────────


class MachinePlanningRequest(BaseModel):
    tending_load: float = Field(..., ge=0, le=100)
    default_unattended_share: float = Field(..., ge=0, le=100)
    plannable_share: float = Field(..., ge=0, le=100)
    # weekday (0=Monday..6=Sunday) -> hours the machine may run unattended
    unattended_weekly_hours: dict[int, list[WorkIntervalSchema]]


class MachinePlanningResponse(ResponseModel):
    machine_id: int
    tending_load: float
    default_unattended_share: float
    plannable_share: float
    unattended_weekly_hours: dict[int, list[WorkIntervalSchema]]
    changed: datetime | None
