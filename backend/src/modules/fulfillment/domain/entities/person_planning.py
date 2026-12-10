"""
What planning knows about a person: the default shift, a daily maximum and
the share of the shift that can be planned, the days the person is absent
and the days they work another shift or longer. A person without a planning
row reads as no default shift, no daily maximum and the default share; a
person without a default shift has no minutes to plan except on the days of
their shift exceptions.
"""

from dataclasses import dataclass
from datetime import date
from datetime import datetime

from src.shared_kernel.domain.entities.base import Entity

# The share of a person's shift that planning counts with, in percent: the
# rest covers the small things nobody books.
DEFAULT_PERSON_PLANNABLE_SHARE = 70.0


@dataclass
class PersonPlanning(Entity):
    user_id: int
    default_shift_id: int | None = None
    # At most this many minutes a day, whatever the shift; None caps nothing.
    max_daily_minutes: int | None = None
    plannable_share: float = DEFAULT_PERSON_PLANNABLE_SHARE
    changed: datetime | None = None
    changed_by_id: int | None = None

    @classmethod
    def default_for(cls, user_id: int) -> "PersonPlanning":
        return cls(id=0, user_id=user_id)


@dataclass
class PersonAbsence(Entity):
    user_id: int
    absence_date: date
    # Minutes absent on that day; None is the whole day.
    minutes: int | None
    entered_by_id: int
    created: datetime
    entered_by_full_name: str = ""

    @property
    def is_full_day(self) -> bool:
        return self.minutes is None


@dataclass
class PersonShiftException(Entity):
    """One day on which a person works a named shift instead of their
    default shift, extra minutes at the end of the day's shift, or both."""

    user_id: int
    exception_date: date
    # The shift worked that day; None keeps the default shift.
    shift_id: int | None
    # Minutes on top of the day's shift, added to its interval that ends last.
    extra_minutes: int | None
    entered_by_id: int
    created: datetime
    entered_by_full_name: str = ""
