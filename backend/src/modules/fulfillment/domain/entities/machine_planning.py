"""
What planning knows about a machine beyond its calendar. The tending load
is how much of a person the machine binds while it processes attended, so
an operator who tends two machines at once costs half a person on each.
The default unattended share is the part of processing that runs without
people when a lot step does not say otherwise. The plannable share and
the unattended hours are read by the experimental scheduler only; the
current walk and the crew load ignore them. Every share is a percentage.
"""

from dataclasses import dataclass
from dataclasses import field
from datetime import datetime

from src.modules.fulfillment.domain.value_objects.work_interval import DayHours
from src.shared_kernel.domain.entities.base import Entity

DEFAULT_TENDING_LOAD = 100.0
DEFAULT_UNATTENDED_SHARE = 0.0
DEFAULT_MACHINE_PLANNABLE_SHARE = 90.0


def no_unattended_hours() -> dict[int, DayHours]:
    return {day: () for day in range(7)}


@dataclass
class MachinePlanning(Entity):
    machine_id: int
    tending_load: float = DEFAULT_TENDING_LOAD
    default_unattended_share: float = DEFAULT_UNATTENDED_SHARE
    plannable_share: float = DEFAULT_MACHINE_PLANNABLE_SHARE
    # Weekday (0 is Monday) to the hours the machine may run without
    # anybody present, beyond its calendar.
    unattended_weekly_hours: dict[int, DayHours] = field(default_factory=no_unattended_hours)
    changed: datetime | None = None
    changed_by_id: int | None = None

    @classmethod
    def default_for(cls, machine_id: int) -> "MachinePlanning":
        return cls(id=0, machine_id=machine_id)
