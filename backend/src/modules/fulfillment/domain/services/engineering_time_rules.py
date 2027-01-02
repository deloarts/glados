"""
Costs an engineering time entry. No I/O.

The rate is the one in force on the day worked, and it is kept from then on.
Correcting the minutes uses the kept rate, and only another day looks the
rate up again.
"""

from collections.abc import Iterable
from datetime import date

from src.modules.fulfillment.domain.entities.cost_rate import CostRate
from src.modules.fulfillment.domain.entities.engineering_time import EngineeringTime
from src.modules.fulfillment.domain.errors import EngineeringTimeInFutureError
from src.modules.fulfillment.domain.services.cost_rate_rules import rates_on
from src.modules.fulfillment.domain.value_objects.cost_rate_kind import CostRateKind


def assert_not_in_future(worked_on: date, today: date) -> None:
    if worked_on > today:
        raise EngineeringTimeInFutureError(
            f"Time worked on {worked_on.isoformat()} cannot be entered before that day."
        )


def apply_rate(entry: EngineeringTime, rates: Iterable[CostRate]) -> bool:
    """Freezes the engineering rate of the entry's day. Returns False and
    leaves the entry without a cost when no rate covers the day."""
    rate = rates_on(rates, entry.worked_on).get((CostRateKind.ENGINEERING_LABOUR, None))
    entry.rate_id = rate.id if rate else None
    entry.hourly = rate.amount if rate else None
    recompute(entry)
    return rate is not None


def recompute(entry: EngineeringTime) -> None:
    """The amount of the entry's minutes at the rate it keeps."""
    entry.amount = None if entry.hourly is None else round(entry.minutes * entry.hourly / 60)
