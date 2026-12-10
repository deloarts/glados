"""
A shift: named working hours per weekday, in the shape of a machine
calendar. A person works their default shift, and the crew load counts a
person's minutes on a day from it. Plant holidays close every shift.
"""

from dataclasses import dataclass
from datetime import date
from datetime import datetime

from src.modules.fulfillment.domain.value_objects.work_interval import DayHours
from src.modules.fulfillment.domain.value_objects.work_interval import day_intervals
from src.shared_kernel.domain.entities.base import Entity


@dataclass
class Shift(Entity):
    # ── Server-managed ────────────────────────────────────────────────
    created: datetime
    changed: datetime | None
    changes: list[str]
    archived: bool

    # ── Core fields ───────────────────────────────────────────────────
    name: str
    # Weekday (0 is Monday) to the shift's working intervals on that day.
    weekly_hours: dict[int, DayHours]
    note: str | None

    # ── Audit ─────────────────────────────────────────────────────────
    creator_id: int
    creator_full_name: str = ""
    changed_by_id: int | None = None
    changed_by_full_name: str | None = None

    # Position in the hand-kept order of the shifts (shared_kernel list_order).
    sort_order: int = 0

    def has_hours_on(self, day: date) -> bool:
        """Whether the shift has working time on the weekday of `day`,
        whatever the holidays say."""
        return bool(day_intervals(self.weekly_hours.get(day.weekday(), ())))
