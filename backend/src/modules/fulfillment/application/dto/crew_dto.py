"""
DTOs for crews, shifts and what planning knows about people and machines.
Shares are percentages.
"""

from datetime import date
from datetime import datetime

from pydantic import BaseModel
from pydantic import Field

from src.modules.fulfillment.application.dto.machine_calendar_dto import WorkIntervalDto
from src.modules.platform.application.dto.base import ResultBase
from src.modules.platform.application.dto.base import ResultModel

# ── Crews ─────────────────────────────────────────────────────────────


class CrewMemberInput(BaseModel):
    user_id: int = Field(..., gt=0)
    is_lead: bool = False


class SaveCrewCommand(BaseModel):
    """Create, or a full update: every field replaces the stored one."""

    name: str = Field(..., min_length=1)
    note: str | None = None
    members: list[CrewMemberInput] = Field(default_factory=list)
    fabrication_method_ids: list[int] = Field(default_factory=list)
    inspection_method_ids: list[int] = Field(default_factory=list)


class CrewMemberResult(ResultModel):
    user_id: int
    full_name: str
    is_lead: bool
    is_active: bool


class CrewResult(ResultBase):
    created: datetime
    changed: datetime | None
    archived: bool
    name: str
    note: str | None
    members: list[CrewMemberResult]
    fabrication_method_ids: list[int]
    inspection_method_ids: list[int]
    creator_id: int
    creator_full_name: str
    changed_by_id: int | None
    changed_by_full_name: str | None
    changes: list[str]


# ── Shifts ────────────────────────────────────────────────────────────


class SaveShiftCommand(BaseModel):
    name: str = Field(..., min_length=1)
    note: str | None = None
    weekly_hours: dict[int, list[WorkIntervalDto]]


class ShiftResult(ResultBase):
    created: datetime
    changed: datetime | None
    archived: bool
    name: str
    note: str | None
    weekly_hours: dict[int, list[WorkIntervalDto]]
    # The working minutes of the shift over a week.
    weekly_minutes: int
    creator_id: int
    creator_full_name: str
    changed_by_id: int | None
    changed_by_full_name: str | None
    changes: list[str]


# ── People ────────────────────────────────────────────────────────────


class UpdatePersonPlanningCommand(BaseModel):
    """A full update of a person's planning row."""

    default_shift_id: int | None = Field(default=None, gt=0)
    max_daily_minutes: int | None = Field(default=None, gt=0)
    plannable_share: float = Field(..., ge=0, le=100)


class PersonResult(ResultModel):
    """A member of at least one crew, with what planning knows about them."""

    user_id: int
    full_name: str
    crew_ids: list[int]
    lead_of_crew_ids: list[int]
    default_shift_id: int | None
    max_daily_minutes: int | None
    plannable_share: float


class SavePersonAbsenceCommand(BaseModel):
    absence_date: date
    # Minutes absent; None is the whole day.
    minutes: int | None = Field(default=None, gt=0)


class PersonAbsenceResult(ResultBase):
    user_id: int
    absence_date: date
    minutes: int | None
    entered_by_id: int
    entered_by_full_name: str
    created: datetime


class SavePersonShiftExceptionCommand(BaseModel):
    exception_date: date
    # The shift worked that day; None keeps the default shift.
    shift_id: int | None = Field(default=None, gt=0)
    # Minutes on top of the day's shift; None adds none.
    extra_minutes: int | None = Field(default=None, gt=0)


class SavePersonShiftWeekCommand(BaseModel):
    # Any day of the ISO week the shift is set for.
    week_date: date
    shift_id: int = Field(..., gt=0)


class PersonShiftExceptionResult(ResultBase):
    user_id: int
    exception_date: date
    shift_id: int | None
    extra_minutes: int | None
    entered_by_id: int
    entered_by_full_name: str
    created: datetime


# ── Machines ──────────────────────────────────────────────────────────


class SaveMachinePlanningCommand(BaseModel):
    tending_load: float = Field(..., ge=0, le=100)
    default_unattended_share: float = Field(..., ge=0, le=100)
    plannable_share: float = Field(..., ge=0, le=100)
    unattended_weekly_hours: dict[int, list[WorkIntervalDto]]


class MachinePlanningResult(ResultModel):
    machine_id: int
    tending_load: float
    default_unattended_share: float
    plannable_share: float
    unattended_weekly_hours: dict[int, list[WorkIntervalDto]]
    changed: datetime | None
