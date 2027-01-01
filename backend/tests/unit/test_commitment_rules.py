"""
The commitment rules on plain orders: which orders an extension commits,
which committed orders "re-date" moves, when a resource's commitment is
stale, and whether a plan shifts a committed order or breaks its
commitment.
"""

from dataclasses import replace
from datetime import UTC
from datetime import date
from datetime import datetime
from datetime import timedelta
from zoneinfo import ZoneInfo

from src.modules.fulfillment.domain.services.commitment_rules import commitment_changes
from src.modules.fulfillment.domain.services.commitment_rules import is_committed_day_late
from src.modules.fulfillment.domain.services.commitment_rules import redated_days
from src.modules.fulfillment.domain.services.commitment_rules import resource_commitments
from src.modules.fulfillment.domain.services.commitment_rules import to_commit
from src.modules.fulfillment.domain.services.commitment_rules import working_days_after
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import (
    build_machine_calendar,
)
from src.modules.fulfillment.domain.value_objects.production_status import ProductionOrderStatus
from tests.unit.auto_plan._helpers import DEFAULT_WEEKLY_HOURS
from tests.unit.auto_plan._helpers import make_order

ZONE = ZoneInfo("Europe/Vienna")
CALENDAR = build_machine_calendar(DEFAULT_WEEKLY_HOURS, None, {}, zone=ZONE)
# Thursday 2026-03-05; the default week works Monday to Friday.
THURSDAY = date(2026, 3, 5)
MONDAY = date(2026, 3, 9)
HORIZON_END = datetime(2026, 3, 12, tzinfo=ZONE).astimezone(UTC)


def _at(day: date, hour: int = 8) -> datetime:
    return datetime(day.year, day.month, day.day, hour, tzinfo=ZONE).astimezone(UTC)


def _committed(order_id: int, day: date, start: date, machine_id: int | None = 1):
    order = make_order(order_id, lot_id=1, machine_id=machine_id, planned_start=_at(start))
    return replace(order, committed_plan_id=7, committed_day=day)


def test_an_extension_commits_the_open_provisional_dated_orders_inside_the_horizon() -> None:
    inside = make_order(1, lot_id=1, machine_id=1, planned_start=_at(MONDAY))
    beyond = make_order(2, lot_id=1, machine_id=1, planned_start=HORIZON_END + timedelta(hours=1))
    undated = make_order(3, lot_id=1, machine_id=1)
    done = make_order(
        4, lot_id=1, machine_id=1, planned_start=_at(MONDAY), status=ProductionOrderStatus.COMPLETED
    )
    committed = _committed(5, MONDAY, MONDAY)

    assert to_commit([inside, beyond, undated, done, committed], HORIZON_END) == [inside]


def test_re_dating_takes_the_forecast_day_of_committed_orders_that_left_their_day() -> None:
    kept = _committed(1, MONDAY, MONDAY)
    slipped = _committed(2, MONDAY, date(2026, 3, 10))
    provisional = make_order(3, lot_id=1, planned_start=_at(date(2026, 3, 10)))

    assert redated_days([kept, slipped, provisional], ZONE) == {2: date(2026, 3, 10)}


def test_a_committed_order_that_will_not_start_on_its_day_is_late() -> None:
    def late(order, today=THURSDAY) -> bool:
        return is_committed_day_late(order, order.planned_start, today, ZONE)

    tuesday = date(2026, 3, 10)
    on_its_day = _committed(1, MONDAY, MONDAY)
    slipped = _committed(2, MONDAY, tuesday)
    undated = replace(on_its_day, planned_start=None)
    # Half past eleven in the evening in UTC is already Tuesday in Vienna.
    at_night = replace(on_its_day, planned_start=datetime(2026, 3, 9, 23, 30, tzinfo=UTC))

    assert not late(on_its_day)
    assert late(slipped)
    assert late(at_night)
    assert not late(undated, today=MONDAY)
    assert late(undated, today=tuesday)
    assert not late(replace(slipped, status=ProductionOrderStatus.IN_PROGRESS))
    assert not late(replace(slipped, committed_plan_id=None, committed_day=None))


def test_working_days_skip_the_weekend() -> None:
    assert working_days_after(THURSDAY, MONDAY, CALENDAR) == 2
    assert working_days_after(MONDAY, MONDAY, CALENDAR) == 0


def _overview(orders, last_commits, today=MONDAY):
    return resource_commitments(orders, last_commits, HORIZON_END, today, 2, CALENDAR, ZONE)


def test_a_resource_without_a_commit_is_stale_once_it_has_an_order_to_commit() -> None:
    new = make_order(1, lot_id=1, machine_id=1, planned_start=_at(MONDAY))
    far = make_order(2, lot_id=1, machine_id=2, planned_start=HORIZON_END + timedelta(days=3))

    [machine_1, machine_2] = _overview([new, far], {})

    assert (machine_1.resource, machine_1.stale, machine_1.new_orders) == ((1, None), True, 1)
    assert (machine_2.resource, machine_2.stale, machine_2.new_orders) == ((2, None), False, 0)


def test_a_commit_goes_stale_after_the_set_working_days_once_there_is_work_to_commit() -> None:
    order = _committed(1, date(2026, 3, 11), date(2026, 3, 11))
    new = make_order(2, lot_id=1, machine_id=1, planned_start=_at(MONDAY))
    last = {(1, None): _at(THURSDAY)}

    [fresh] = _overview([order, new], last, today=date(2026, 3, 6))
    [stale] = _overview([order, new], last, today=MONDAY)
    [quiet] = _overview([order], last, today=MONDAY)

    assert (fresh.stale, fresh.last_commit, fresh.committed_through) == (
        False,
        THURSDAY,
        date(2026, 3, 11),
    )
    assert stale.stale
    assert not quiet.stale


def test_a_commitment_that_ends_before_today_has_run_out() -> None:
    order = _committed(1, THURSDAY, THURSDAY)

    [entry] = _overview([order], {(1, None): _at(MONDAY)}, today=date(2026, 3, 10))

    assert entry.stale


def test_pool_and_manual_orders_are_their_own_resources() -> None:
    pooled = make_order(1, lot_id=1, machine_pool_id=3, planned_start=_at(MONDAY))
    manual = make_order(2, lot_id=1, planned_start=_at(MONDAY))
    on_machine = make_order(3, lot_id=1, machine_id=1, planned_start=_at(MONDAY))

    resources = [entry.resource for entry in _overview([pooled, manual, on_machine], {})]

    assert resources == [(1, None), (None, None), (None, 3)]


def test_a_move_within_the_committed_day_is_no_change() -> None:
    before = _committed(1, MONDAY, MONDAY)
    after = replace(before, planned_start=_at(MONDAY, hour=13))

    assert commitment_changes([before], {1: after}, ZONE) == ([], [])


def test_a_plan_that_brings_a_slipped_order_back_to_its_committed_day_shifts_it() -> None:
    slipped = _committed(1, MONDAY, date(2026, 3, 10))
    after = replace(slipped, planned_start=_at(MONDAY, hour=14))

    shifted, broken = commitment_changes([slipped], {1: after}, ZONE)

    assert [c.order_id for c in shifted] == [1]
    assert broken == []


def test_a_plan_breaks_a_commitment_that_leaves_its_day_or_its_machine() -> None:
    later = _committed(1, MONDAY, MONDAY)
    moved = _committed(2, MONDAY, MONDAY)
    after = {
        1: replace(later, planned_start=_at(date(2026, 3, 10))),
        2: replace(moved, machine_id=4),
    }

    shifted, broken = commitment_changes([later, moved], after, ZONE)

    assert shifted == []
    assert [(c.order_id, c.moved) for c in broken] == [(1, False), (2, True)]


def test_a_commitment_change_names_the_lot_and_the_item_of_its_order() -> None:
    before = _committed(1, MONDAY, MONDAY)

    _, broken = commitment_changes([before], {1: replace(before, machine_id=4)}, ZONE)

    assert [(c.lot_number, c.made_item_part_number, c.made_item_revision) for c in broken] == [
        (before.lot_number, before.made_item_part_number, before.made_item_revision)
    ]


def test_a_plan_that_keeps_an_already_slipped_order_on_its_day_changes_nothing() -> None:
    # Committed for Monday, forecast on Tuesday before the plan, still on
    # Tuesday after it: the plan neither broke nor moved the commitment.
    slipped = _committed(1, MONDAY, date(2026, 3, 10))
    after = replace(slipped, planned_start=_at(date(2026, 3, 10), hour=14))

    assert commitment_changes([slipped], {1: after}, ZONE) == ([], [])


def test_a_provisional_or_unchanged_order_is_no_commitment_change() -> None:
    provisional = make_order(1, lot_id=1, machine_id=1, planned_start=_at(MONDAY))
    unchanged = _committed(2, MONDAY, MONDAY)
    after = {1: replace(provisional, planned_start=_at(date(2026, 3, 10))), 2: unchanged}

    assert commitment_changes([provisional, unchanged], after, ZONE) == ([], [])
