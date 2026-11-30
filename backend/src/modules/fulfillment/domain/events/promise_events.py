"""
Events of the lot and project promises: a buffer status changed colour and
the new colour held for the hysteresis time. Only changes between green,
yellow and red raise one.
"""

from dataclasses import dataclass
from datetime import date
from datetime import datetime

from src.shared_kernel.domain.events.base import DomainEvent


@dataclass(frozen=True)
class LotPromiseChanged(DomainEvent):
    lot_id: int
    lot_number: str
    project_id: int
    project_number: str
    # PromiseStatus values.
    previous_status: str
    status: str
    # PromiseReason value.
    reason: str
    forecast_finish: datetime | None
    target_date: date | None
    estimated: bool
    assumed: bool


@dataclass(frozen=True)
class ProjectPromiseChanged(DomainEvent):
    project_id: int
    project_number: str
    previous_status: str
    status: str
    reason: str
    forecast_finish: datetime | None
    target_date: date | None
    # The lot whose forecast finish is the project's.
    deciding_lot_number: str | None
    estimated: bool
    assumed: bool
