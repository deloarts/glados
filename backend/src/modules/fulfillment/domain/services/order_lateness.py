"""
When a production order will be delivered late.

An order is delivery late while it is open and its lot will miss the lot's
target date: the lot's promise is red, or the date has passed. The rule reads
the lot, so a first step that is itself on time is late with its lot. The
other kind of late, a committed order that will not start on its committed
day, is commitment_rules.is_committed_day_late.

The production order repository mirrors both rules in SQL for its filter and
its sort.
"""

from datetime import date
from datetime import datetime
from datetime import tzinfo

from src.modules.fulfillment.domain.services.commitment_rules import day_of
from src.modules.fulfillment.domain.value_objects.production_status import (
    TERMINAL_PRODUCTION_ORDER_STATUSES,
)
from src.modules.fulfillment.domain.value_objects.production_status import ProductionOrderStatus
from src.modules.fulfillment.domain.value_objects.promise_status import PromiseStatus


def is_delivery_late(
    status: ProductionOrderStatus,
    promise_status: PromiseStatus | None,
    target_date: date | None,
    today: date,
) -> bool:
    """A lot without a promise or without a target date is never late."""
    if status in TERMINAL_PRODUCTION_ORDER_STATUSES or target_date is None:
        return False
    return promise_status == PromiseStatus.RED or target_date < today


def delivery_days_late(
    target_date: date, forecast_finish: datetime | None, today: date, zone: tzinfo
) -> int | None:
    """The days between the target date and the forecast finish, or today when
    that is later. None when nothing is late by the day, for example while a
    red promise is held although its forecast is back in time."""
    finish = max(today, day_of(forecast_finish, zone)) if forecast_finish is not None else today
    days = (finish - target_date).days
    return days if days > 0 else None
