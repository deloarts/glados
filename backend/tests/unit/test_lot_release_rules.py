"""
The release of a lot and the expected setup on plain entities: which lots
the release mode releases by itself, when a lot is ready for release, that
an unreleased lot's orders are never committed, are planned behind the
released ones and come last on the infoscreen, and how an expected setup
changes the planned duration and is flagged once another order stands
before it.
"""

from dataclasses import replace
from datetime import UTC
from datetime import date
from datetime import datetime

import pytest

from src.modules.fulfillment.domain.entities.lot_step import LotStep
from src.modules.fulfillment.domain.services.commitment_rules import to_commit
from src.modules.fulfillment.domain.services.expected_setup import assessed_for_other_predecessor
from src.modules.fulfillment.domain.services.expected_setup import planning_duration_minutes
from src.modules.fulfillment.domain.services.expected_setup import previous_order_ids
from src.modules.fulfillment.domain.services.lot_release import ready_for_release
from src.modules.fulfillment.domain.services.lot_release import releases_by_itself
from src.modules.fulfillment.domain.services.promise import MATERIAL_READY
from src.modules.fulfillment.domain.services.promise import MaterialReadiness
from src.modules.fulfillment.domain.services.scheduling import build_machine_calendar
from src.modules.fulfillment.domain.services.scheduling.engine import EngineSnapshot
from src.modules.fulfillment.domain.services.scheduling.engine import repair_schedule
from src.modules.fulfillment.domain.value_objects.lot_status import LotStatus
from src.modules.fulfillment.domain.value_objects.production_status import ProductionOrderStatus
from src.modules.fulfillment.domain.value_objects.promise_status import MaterialReadinessKind
from src.modules.fulfillment.domain.value_objects.release_mode import ReleaseMode
from src.read.domain.services.infoscreen_feed_rules import current_and_next
from tests.unit.auto_plan._helpers import make_lot
from tests.unit.auto_plan._helpers import make_order
from tests.unit.scheduling_engine._instances import NOW
from tests.unit.scheduling_engine._instances import WEEK
from tests.unit.scheduling_service._helpers import make_context

HORIZON_LAST_DAY = date(2026, 3, 9)


@pytest.mark.parametrize(
    ("mode", "status", "ready", "released"),
    [
        (ReleaseMode.OFF, LotStatus.PLANNED, False, True),
        (ReleaseMode.AUTOMATIC, LotStatus.PLANNED, True, True),
        (ReleaseMode.AUTOMATIC, LotStatus.PLANNED, False, False),
        (ReleaseMode.MANUAL, LotStatus.PLANNED, True, False),
        (ReleaseMode.MANUAL, LotStatus.IN_PROGRESS, False, True),
        (ReleaseMode.OFF, LotStatus.COMPLETED, True, False),
    ],
)
def test_the_release_mode_releases_a_lot_by_itself(
    mode: ReleaseMode, status: LotStatus, ready: bool, released: bool
) -> None:
    lot = replace(make_lot(1), status=status)

    assert releases_by_itself(lot, mode, ready=ready) is released


def test_a_released_lot_is_never_released_again() -> None:
    lot = replace(make_lot(1), released_at=datetime(2026, 3, 2, tzinfo=UTC))

    assert releases_by_itself(lot, ReleaseMode.OFF, ready=True) is False


@pytest.mark.parametrize(
    ("material", "ready"),
    [
        (MATERIAL_READY, True),
        (MaterialReadiness(MaterialReadinessKind.DATED, date(2026, 3, 6)), True),
        (MaterialReadiness(MaterialReadinessKind.DATED, HORIZON_LAST_DAY), True),
        (MaterialReadiness(MaterialReadinessKind.DATED, date(2026, 3, 10)), False),
        (MaterialReadiness(MaterialReadinessKind.ASSUMED, date(2026, 3, 6)), False),
    ],
)
def test_a_lot_is_ready_once_its_material_is_there_or_dated_inside_the_horizon(
    material: MaterialReadiness, ready: bool
) -> None:
    assert ready_for_release(material, HORIZON_LAST_DAY) is ready


def test_an_unreleased_lots_orders_are_never_committed() -> None:
    start = datetime(2026, 3, 9, 7, tzinfo=UTC)
    released = make_order(1, lot_id=1, machine_id=1, planned_start=start)
    unreleased = replace(
        make_order(2, lot_id=2, machine_id=1, planned_start=start), lot_released=False
    )

    assert to_commit([released, unreleased], datetime(2026, 3, 12, tzinfo=UTC)) == [released]


def test_the_infoscreen_shows_an_unreleased_lots_orders_after_the_released_ones() -> None:
    running = make_order(1, lot_id=1, machine_id=1, status=ProductionOrderStatus.IN_PROGRESS)
    waiting = replace(make_order(2, lot_id=2, machine_id=1), lot_released=False)
    released = make_order(3, lot_id=3, machine_id=1)

    current, upcoming = current_and_next([running, waiting, released], next_count=2)

    assert current is running
    assert [o.id for o in upcoming] == [3, 2]


def test_an_unreleased_lots_order_is_planned_behind_the_released_ones_of_its_machine() -> None:
    """Order 2 holds the second place but waits for its release, so order 3
    runs before it; the queue places stay as they are."""
    first, waiting, third = (
        make_context(order_id=1, queue_sequence=1),
        replace(make_context(order_id=2, queue_sequence=2), lot_released=False),
        make_context(order_id=3, queue_sequence=3),
    )
    calendar = build_machine_calendar(WEEK, None, {}, zone=UTC)
    snapshot = EngineSnapshot(
        machine_queues={1: [first, waiting, third]},
        machine_calendars={1: calendar},
        pool_queues={},
        pool_members={},
        manual_queue=[],
        manual_calendar=calendar,
        unassigned=[],
        now=NOW,
    )

    placed = sorted(repair_schedule(snapshot).by_machine[1], key=lambda o: o.planned_start)

    assert [order.order_id for order in placed] == [1, 3, 2]


def test_the_previous_order_is_the_one_before_by_queue_place() -> None:
    queue = [
        make_order(5, lot_id=1, machine_id=1, queue_sequence=3),
        make_order(4, lot_id=1, machine_id=1, queue_sequence=1),
        make_order(6, lot_id=1, machine_id=1, queue_sequence=2),
    ]

    assert previous_order_ids(queue) == {4: None, 6: 4, 5: 6}


@pytest.mark.parametrize(
    ("minutes", "recorded", "previous", "flagged"),
    [
        (30, 4, 4, False),
        (30, 4, 6, True),
        (30, None, 6, True),
        (30, 4, None, False),
        (None, 4, 6, False),
    ],
)
def test_an_expected_setup_is_flagged_once_another_order_stands_before_it(
    minutes: int | None, recorded: int | None, previous: int | None, flagged: bool
) -> None:
    order = replace(
        make_order(5, lot_id=1, machine_id=1),
        expected_setup_minutes=minutes,
        expected_setup_predecessor_order_id=recorded,
    )

    assert assessed_for_other_predecessor(order, previous) is flagged


def _step(setup: int | None) -> LotStep:
    return LotStep(
        id=0,
        created=date(2026, 1, 1),
        note=None,
        estimated_setup_minutes=setup,
        estimated_minutes_per_piece=1.0,
        sequence=1,
        creator_id=1,
        fabrication_method_id=1,
        lot_id=1,
        position_id=1,
        source_process_id=None,
    )


@pytest.mark.parametrize(
    ("expected", "duration", "setups", "planned"),
    [
        (None, 100, [20], 100),
        (50, 100, [20, 10], 120),
        (5, 100, [20, None], 85),
        (10, 30, [60], 10),
    ],
)
def test_the_expected_setup_replaces_the_steps_setup_in_the_planned_duration(
    expected: int | None, duration: int, setups: list[int | None], planned: int
) -> None:
    order = replace(
        make_order(1, lot_id=1, duration_minutes=duration), expected_setup_minutes=expected
    )

    assert planning_duration_minutes(order, [_step(s) for s in setups]) == planned
