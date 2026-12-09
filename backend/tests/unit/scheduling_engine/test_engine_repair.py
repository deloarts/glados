"""
The constructive engine's repair mode (domain/services/scheduling/engine/):
on generated instances without pools it dates every order exactly as the
forward walk settles it, flags, reasons, cursors and forecasts included;
with pools the differences fall into the classes the engine names; the
validator passes both schedulers' results and catches a broken one; a wait
cycle comes back undated as in the walk; a dedicated order that waits for
its own pool's order follows it, where the walk needs repeated passes; a
used-up time budget fails the run; and a snapshot reads back from its stored
form unchanged.
"""

from dataclasses import replace
from datetime import UTC
from datetime import datetime
from datetime import timedelta

import pytest
from hypothesis import given

from src.modules.fulfillment.domain.services.scheduling import PredecessorPosition
from src.modules.fulfillment.domain.services.scheduling import ScheduledOrder
from src.modules.fulfillment.domain.services.scheduling import build_machine_calendar
from src.modules.fulfillment.domain.services.scheduling.engine import EngineSnapshot
from src.modules.fulfillment.domain.services.scheduling.engine import EngineTimeBudgetError
from src.modules.fulfillment.domain.services.scheduling.engine import compare_schedules
from src.modules.fulfillment.domain.services.scheduling.engine import repair_schedule
from src.modules.fulfillment.domain.services.scheduling.engine import score_schedule
from src.modules.fulfillment.domain.services.scheduling.engine import snapshot_from_json
from src.modules.fulfillment.domain.services.scheduling.engine import snapshot_hash
from src.modules.fulfillment.domain.services.scheduling.engine import snapshot_to_json
from src.modules.fulfillment.domain.services.scheduling.engine import validate_schedule
from src.modules.fulfillment.domain.value_objects.lot_status import LotPositionKind
from tests.unit.scheduling_engine._instances import NOW
from tests.unit.scheduling_engine._instances import WEEK
from tests.unit.scheduling_engine._instances import instances
from tests.unit.scheduling_engine._instances import placements
from tests.unit.scheduling_engine._instances import walk
from tests.unit.scheduling_service._helpers import make_context


@given(instances())
def test_without_pools_the_engine_dates_every_order_as_the_walk_settles_it(snapshot) -> None:
    expected, actual = walk(snapshot), repair_schedule(snapshot)

    assert placements(actual) == placements(expected)
    assert actual.machine_cursors == expected.machine_cursors
    assert actual.external_forecasts == expected.external_forecasts
    assert actual.unsettled_order_ids == frozenset()


@given(instances())
def test_the_validator_passes_both_schedulers(snapshot) -> None:
    assert validate_schedule(snapshot, walk(snapshot)) == []
    assert validate_schedule(snapshot, repair_schedule(snapshot)) == []


@given(instances(pools=True))
def test_with_pools_the_engine_differs_only_where_an_order_waits_on_a_pool_order(
    snapshot,
) -> None:
    """A pool order goes behind its members' dedicated orders in both, as
    long as those are ready. Where a machine's or a pool's order waits,
    through its chain, on a pool order, the engine places that pool order
    first against the members' current cursors, while the walk repeats
    passes and may sequence the pool differently or never settle. The
    engine always dates the whole snapshot, and its result is valid."""
    expected = walk(snapshot)
    actual = repair_schedule(snapshot)
    assert validate_schedule(snapshot, actual) == []
    if expected.unsettled_order_ids or _an_order_waits_on_a_pool_order(snapshot):
        return
    assert placements(actual) == placements(expected)


def _an_order_waits_on_a_pool_order(snapshot: EngineSnapshot) -> bool:
    """Whether an order of a machine queue or a pool waits, directly or
    through earlier positions of any kind, on a position with a pool order."""
    pooled = {ctx.lot_position_id for q in snapshot.pool_queues.values() for ctx in q}
    earlier: dict[int | None, set[int]] = {}
    for ctx in snapshot.contexts():
        earlier.setdefault(ctx.lot_position_id, set()).update(
            p.position_id for p in ctx.predecessor_positions
        )

    def reaches_a_pool(position_ids: set[int], seen: set[int]) -> bool:
        for position_id in position_ids - seen:
            seen.add(position_id)
            if position_id in pooled or reaches_a_pool(earlier.get(position_id, set()), seen):
                return True
        return False

    waiting = [
        *(ctx for q in snapshot.machine_queues.values() for ctx in q),
        *(ctx for q in snapshot.pool_queues.values() for ctx in q),
    ]
    return any(
        reaches_a_pool({p.position_id for p in ctx.predecessor_positions}, set()) for ctx in waiting
    )


@given(instances(pools=True))
def test_a_snapshot_reads_back_from_its_stored_form(snapshot) -> None:
    document = snapshot_to_json(snapshot)

    again = snapshot_from_json(document)

    assert snapshot_to_json(again) == document
    assert snapshot_hash(snapshot_to_json(again)) == snapshot_hash(document)
    assert placements(walk(again)) == placements(walk(snapshot))


def _chain(*, first_machine: int, second_machine: int, second_sequence: int = 1) -> EngineSnapshot:
    """Two orders of one lot: position 10 on the first machine, then
    position 20 on the second."""
    first = replace(make_context(order_id=1, queue_sequence=1), lot_id=1, lot_position_id=10)
    second = replace(
        make_context(order_id=2, queue_sequence=second_sequence, position_sequence=2),
        lot_id=1,
        lot_position_id=20,
        predecessor_positions=(
            PredecessorPosition(
                position_id=10,
                sequence=1,
                kind=LotPositionKind.INTERNAL.value,
                external_ready_at=None,
                stored_internal_ready_at=None,
            ),
        ),
    )
    calendar = build_machine_calendar(WEEK, None, {}, zone=UTC)
    queues: dict[int, list] = {}
    queues.setdefault(first_machine, []).append(first)
    queues.setdefault(second_machine, []).append(second)
    return EngineSnapshot(
        machine_queues=queues,
        machine_calendars={1: calendar, 2: calendar},
        pool_queues={},
        pool_members={},
        manual_queue=[],
        manual_calendar=calendar,
        unassigned=[],
        now=NOW,
    )


def test_a_step_starts_when_its_predecessor_on_another_machine_ends() -> None:
    snapshot = _chain(first_machine=1, second_machine=2)

    result = repair_schedule(snapshot)

    first, second = result.by_machine[1][0], result.by_machine[2][0]
    assert first.planned_end == datetime(2026, 7, 27, 11, 0, tzinfo=UTC)
    assert second.planned_start == first.planned_end
    assert placements(result) == placements(walk(snapshot))


def test_a_step_queued_ahead_of_its_own_predecessor_comes_back_undated() -> None:
    snapshot = _chain(first_machine=1, second_machine=1, second_sequence=0)

    result = repair_schedule(snapshot)

    assert [(s.order_id, s.planned_start) for s in result.by_machine[1]] == [(1, None), (2, None)]
    assert all("chain_cycle" in s.conflicts for s in result.by_machine[1])
    assert placements(result) == placements(walk(snapshot))


def test_a_dedicated_order_on_a_member_waiting_for_its_pool_follows_the_pool_order() -> None:
    """Machine 1's own order waits for the pool order, so nothing dedicated
    is ready and the pool order goes first, onto member 1 by the tie on
    member id; machine 1's own order follows it there. The walk settles this
    only by repeating passes."""
    snapshot = _chain(first_machine=1, second_machine=1)
    pooled = replace(snapshot.machine_queues[1][0], machine_pool_id=7)
    snapshot = replace(
        snapshot,
        machine_queues={1: [snapshot.machine_queues[1][1]]},
        pool_queues={7: [pooled]},
        pool_members={7: [1, 2]},
    )

    result = repair_schedule(snapshot)

    (pool_order,) = result.by_pool[7]
    (dedicated,) = result.by_machine[1]
    assert (pool_order.order_id, pool_order.trial_machine_id) == (1, 1)
    assert (pool_order.planned_start, pool_order.planned_end) == (
        datetime(2026, 7, 27, 10, 0, tzinfo=UTC),
        datetime(2026, 7, 27, 11, 0, tzinfo=UTC),
    )
    assert (dedicated.order_id, dedicated.planned_start, dedicated.planned_end) == (
        2,
        datetime(2026, 7, 27, 11, 0, tzinfo=UTC),
        datetime(2026, 7, 27, 12, 0, tzinfo=UTC),
    )
    assert validate_schedule(snapshot, result) == []


def test_a_used_up_time_budget_ends_the_run() -> None:
    with pytest.raises(EngineTimeBudgetError):
        repair_schedule(_chain(first_machine=1, second_machine=2), should_stop=lambda: True)


def test_the_validator_names_every_rule_a_broken_schedule_breaks() -> None:
    snapshot = _chain(first_machine=1, second_machine=2)
    good = repair_schedule(snapshot)
    first = good.by_machine[1][0]
    assert first.planned_start is not None
    early = first.planned_start - timedelta(hours=3)
    broken = replace(
        good,
        by_machine={
            1: [ScheduledOrder(1, early, early + timedelta(hours=1), [])],
            2: [ScheduledOrder(2, first.planned_start, first.planned_start, [])],
        },
    )

    rules = {(v.order_id, v.rule) for v in validate_schedule(snapshot, broken)}

    assert (1, "in_the_past") in rules
    assert (1, "outside_working_time") in rules
    assert (2, "outside_working_time") in rules
    missing = replace(good, by_machine={1: list(good.by_machine[1]), 2: []})
    assert [v.rule for v in validate_schedule(snapshot, missing)] == ["missing"]


def test_two_orders_sharing_a_machine_overlap_only_with_the_flag() -> None:
    snapshot = _chain(first_machine=1, second_machine=2)
    good = repair_schedule(snapshot)
    first = good.by_machine[1][0]
    overlapping = replace(
        good,
        by_machine={
            1: [first, replace(good.by_machine[2][0], planned_start=first.planned_start)],
            2: [],
        },
    )

    rules = [v.rule for v in validate_schedule(snapshot, overlapping)]

    assert "unflagged_overlap" in rules


def test_the_score_and_the_comparison_count_what_differs() -> None:
    snapshot = _chain(first_machine=1, second_machine=2)
    late_snapshot = replace(
        snapshot,
        machine_queues={
            1: [replace(snapshot.machine_queues[1][0], target_date=NOW.date())],
            2: [replace(snapshot.machine_queues[2][0], target_date=NOW.date())],
        },
    )
    reference = repair_schedule(late_snapshot)
    later = replace(
        reference,
        by_machine={
            **reference.by_machine,
            2: [
                replace(
                    reference.by_machine[2][0],
                    planned_start=datetime(2026, 7, 28, 8, 0, tzinfo=UTC),
                    planned_end=datetime(2026, 7, 28, 9, 0, tzinfo=UTC),
                    conflicts=["past_target_date"],
                )
            ],
        },
    )

    assert score_schedule(late_snapshot, reference).late_lot_days == 0
    assert score_schedule(late_snapshot, later).late_orders == 1
    assert score_schedule(late_snapshot, later).late_lot_days == 1
    comparison = compare_schedules(late_snapshot, reference, later)
    assert (comparison.orders, comparison.moved, comparison.started_later) == (2, 1, 1)
    assert comparison.lots_finishing_later == 1
    assert comparison.largest_shift_minutes == 21 * 60
