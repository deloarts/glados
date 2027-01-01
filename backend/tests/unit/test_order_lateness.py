"""When an order counts as delivery late, and by how many days."""

from datetime import UTC
from datetime import date
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from src.modules.fulfillment.domain.services.order_lateness import delivery_days_late
from src.modules.fulfillment.domain.services.order_lateness import is_delivery_late
from src.modules.fulfillment.domain.value_objects.production_status import ProductionOrderStatus
from src.modules.fulfillment.domain.value_objects.promise_status import PromiseStatus

TODAY = date(2026, 3, 5)
AHEAD = date(2026, 3, 20)
PAST = date(2026, 3, 4)
QUEUED = ProductionOrderStatus.QUEUED


@pytest.mark.parametrize(
    ("status", "promise", "target", "late"),
    [
        (QUEUED, PromiseStatus.RED, AHEAD, True),
        (ProductionOrderStatus.IN_PROGRESS, PromiseStatus.RED, AHEAD, True),
        (ProductionOrderStatus.PAUSED, PromiseStatus.RED, AHEAD, True),
        (QUEUED, PromiseStatus.YELLOW, AHEAD, False),
        (QUEUED, PromiseStatus.YELLOW, TODAY, False),
        (QUEUED, PromiseStatus.UNKNOWN, PAST, True),
        (QUEUED, PromiseStatus.RED, None, False),
        (QUEUED, None, None, False),
        (ProductionOrderStatus.COMPLETED, PromiseStatus.RED, PAST, False),
        (ProductionOrderStatus.CANCELED, PromiseStatus.RED, PAST, False),
    ],
)
def test_an_open_order_is_late_when_its_lot_misses_the_target_date(
    status, promise, target, late
) -> None:
    assert is_delivery_late(status, promise, target, TODAY) is late


@pytest.mark.parametrize(
    ("target", "finish", "days"),
    [
        (PAST, None, 1),
        (PAST, datetime(2026, 3, 1, 12, tzinfo=UTC), 1),
        (AHEAD, datetime(2026, 3, 22, 12, tzinfo=UTC), 2),
        # Half past eleven in the evening in UTC is the next day in Vienna.
        (AHEAD, datetime(2026, 3, 20, 23, 30, tzinfo=UTC), 1),
        (AHEAD, datetime(2026, 3, 19, 12, tzinfo=UTC), None),
    ],
)
def test_days_late_count_from_the_later_of_today_and_the_forecast(target, finish, days) -> None:
    assert delivery_days_late(target, finish, TODAY, ZoneInfo("Europe/Vienna")) == days
