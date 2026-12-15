"""
Unit tests for AutoPlan machine/pool selection and dispatch strategies.
No database, no HTTP, pure functions only.
"""

from datetime import UTC
from datetime import datetime
from datetime import timedelta

from src.modules.fulfillment.domain.services.scheduling import build_machine_calendar
from src.modules.fulfillment.domain.services.scheduling import resolve_best_machine
from src.modules.fulfillment.domain.services.scheduling import resolve_best_pool
from tests.unit.scheduling_service._helpers import MONDAY
from tests.unit.scheduling_service._helpers import WEEKDAY_HOURS
from tests.unit.scheduling_service._helpers import make_context


def test_resolve_best_machine_returns_none_when_no_eligible_machines():
    ctx = make_context(estimated_duration_minutes=60)
    calendar = build_machine_calendar(WEEKDAY_HOURS, None, {})
    now = datetime.combine(MONDAY, datetime.min.time())
    result = resolve_best_machine(ctx, [], {}, {1: calendar}, now)
    assert result is None


def test_resolve_best_machine_picks_the_earliest_finishing_machine():
    ctx = make_context(estimated_duration_minutes=60)
    calendar = build_machine_calendar(WEEKDAY_HOURS, None, {})
    now = datetime.combine(MONDAY, datetime.min.time())
    # Machine 1's cursor is already at 10:00 (within the working day), so it
    # finishes at 11:00; machine 2 is free from the top of the day and
    # snaps to the 08:00 day-start, finishing at 09:00, sooner, despite
    # being tried second.
    machine_cursors = {
        1: datetime.combine(MONDAY, datetime.min.time()) + timedelta(hours=10),
        2: None,
    }
    calendars = {1: calendar, 2: calendar}
    result = resolve_best_machine(ctx, [1, 2], machine_cursors, calendars, now)
    assert result is not None
    best_machine_id, _ = result
    assert best_machine_id == 2


def test_resolve_best_machine_returns_the_chosen_machines_next_cursor():
    ctx = make_context(estimated_duration_minutes=60)
    calendar = build_machine_calendar(WEEKDAY_HOURS, None, {})
    now = datetime.combine(MONDAY, datetime.min.time())
    result = resolve_best_machine(ctx, [1], {1: None}, {1: calendar}, now)
    assert result is not None
    best_machine_id, next_cursor = result
    assert best_machine_id == 1
    assert next_cursor == datetime.combine(MONDAY, datetime.min.time(), tzinfo=UTC).replace(hour=9)


def test_resolve_best_machine_ignores_queue_lengths_when_a_real_date_exists():
    """A plannable candidate (at least one trial produces a real
    planned_end) must keep picking by earliest finish. The least-loaded
    fallback below only fires when EVERY trial ties at the datetime.max
    sentinel. Machine 2 finishes soonest but is deliberately given a much
    longer queue than machine 1, proving machine_queue_lengths never
    overrides a real date."""
    ctx = make_context(estimated_duration_minutes=60)
    calendar = build_machine_calendar(WEEKDAY_HOURS, None, {})
    now = datetime.combine(MONDAY, datetime.min.time())
    machine_cursors = {
        1: datetime.combine(MONDAY, datetime.min.time()) + timedelta(hours=10),
        2: None,
    }
    calendars = {1: calendar, 2: calendar}
    machine_queue_lengths = {1: 0, 2: 100}  # machine 2 heavily loaded already

    result = resolve_best_machine(
        ctx, [1, 2], machine_cursors, calendars, now, machine_queue_lengths
    )

    assert result is not None
    best_machine_id, _ = result
    assert best_machine_id == 2  # still the earliest-finishing machine


def test_resolve_best_machine_spreads_unplannable_candidates_by_load():
    """An unplannable candidate (chain-unknown, nothing physically
    available yet) returns planned_end=None on EVERY machine, because the
    unknowable state is machine-independent, so every trial ties at the
    datetime.max sentinel and there is no real earliest-finish signal to
    choose by. Without the least-loaded fallback, the strict `<` tie-break
    always keeps whichever machine iterates first, backlogging it with
    every chain-blocked candidate in the run (empirically confirmed: 5
    unplannable candidates x machines [1,2,3] all landed on machine 1).
    Simulates AutoPlan's own loop: each pick's machine_queue_lengths entry
    is bumped before the next candidate is resolved, same as AutoPlan.
    execute() does after every placement."""
    ctx = make_context(
        predecessor_chain_unknown=True,
        upstream_input_available=False,
        position_sequence=2,
    )
    calendar = build_machine_calendar(WEEKDAY_HOURS, None, {})
    now = datetime.combine(MONDAY, datetime.min.time())
    machine_cursors: dict[int, datetime | None] = {1: None, 2: None, 3: None}
    calendars = {1: calendar, 2: calendar, 3: calendar}
    machine_queue_lengths = {1: 0, 2: 0, 3: 0}

    assignments = []
    for _ in range(5):
        result = resolve_best_machine(
            ctx, [1, 2, 3], machine_cursors, calendars, now, machine_queue_lengths
        )
        assert result is not None
        chosen, _ = result
        assignments.append(chosen)
        machine_queue_lengths[chosen] += 1

    assert assignments != [1, 1, 1, 1, 1]
    assert set(assignments) == {1, 2, 3}  # every machine absorbs at least one
    counts = {mid: assignments.count(mid) for mid in (1, 2, 3)}
    assert max(counts.values()) <= 2  # ceil(5/3), never all 5 on one machine


def test_resolve_best_machine_breaks_unplannable_ties_by_ascending_machine_id():
    """Every machine starts at queue length 0 (an equal tie), so the
    fallback's secondary tie-break must be deterministic, ascending
    machine id."""
    ctx = make_context(
        predecessor_chain_unknown=True,
        upstream_input_available=False,
        position_sequence=2,
    )
    calendar = build_machine_calendar(WEEKDAY_HOURS, None, {})
    now = datetime.combine(MONDAY, datetime.min.time())
    calendars = {1: calendar, 2: calendar, 3: calendar}

    result = resolve_best_machine(
        ctx, [3, 2, 1], {1: None, 2: None, 3: None}, calendars, now, {1: 0, 2: 0, 3: 0}
    )

    assert result is not None
    best_machine_id, _ = result
    assert best_machine_id == 1


def test_resolve_best_pool_returns_none_when_no_eligible_pools():
    ctx = make_context(estimated_duration_minutes=60)
    calendar = build_machine_calendar(WEEKDAY_HOURS, None, {})
    now = datetime.combine(MONDAY, datetime.min.time())
    result = resolve_best_pool(ctx, [], {}, {}, {1: calendar}, now)
    assert result is None


def test_resolve_best_pool_picks_the_earliest_finishing_pool():
    """Pool analog of resolve_best_machine_picks_the_earliest_finishing_
    machine, one level up: pool 10's only member (machine 1) is already
    busy until 10:00, pool 20's only member (machine 2) is free from the
    top of the day and finishes sooner despite being tried second."""
    ctx = make_context(estimated_duration_minutes=60)
    calendar = build_machine_calendar(WEEKDAY_HOURS, None, {})
    now = datetime.combine(MONDAY, datetime.min.time())
    machine_cursors = {
        1: datetime.combine(MONDAY, datetime.min.time()) + timedelta(hours=10),
        2: None,
    }
    calendars = {1: calendar, 2: calendar}
    pool_machine_ids = {10: [1], 20: [2]}

    result = resolve_best_pool(ctx, [10, 20], pool_machine_ids, machine_cursors, calendars, now)

    assert result is not None
    best_pool_id, best_member_id, _ = result
    assert best_pool_id == 20
    assert best_member_id == 2


def test_resolve_best_pool_picks_the_earliest_finishing_member_within_a_pool():
    """A pool's own result is whichever of its OWN members finishes this
    candidate earliest, not just whichever member is tried first."""
    ctx = make_context(estimated_duration_minutes=60)
    calendar = build_machine_calendar(WEEKDAY_HOURS, None, {})
    now = datetime.combine(MONDAY, datetime.min.time())
    machine_cursors = {
        1: datetime.combine(MONDAY, datetime.min.time()) + timedelta(hours=10),
        2: None,
    }
    calendars = {1: calendar, 2: calendar}

    result = resolve_best_pool(ctx, [10], {10: [1, 2]}, machine_cursors, calendars, now)

    assert result is not None
    best_pool_id, best_member_id, _ = result
    assert best_pool_id == 10
    assert best_member_id == 2


def test_resolve_best_pool_skips_members_outside_the_run_scope():
    """A member not present in `calendars` (out of this run's cmd.
    machine_ids scope) is simply skipped, not a KeyError."""
    ctx = make_context(estimated_duration_minutes=60)
    calendar = build_machine_calendar(WEEKDAY_HOURS, None, {})
    now = datetime.combine(MONDAY, datetime.min.time())

    result = resolve_best_pool(ctx, [10], {10: [1, 2]}, {1: None}, {1: calendar}, now)

    assert result is not None
    best_pool_id, best_member_id, _ = result
    assert best_pool_id == 10
    assert best_member_id == 1


def test_resolve_best_pool_falls_back_to_least_loaded_when_every_trial_is_unplannable():
    """Mirrors resolve_best_machine's own chain-unknown fallback (see its
    docstring) one level up: every member of every pool returns
    planned_end=None (chain-unknown, nothing physically available yet),
    so there's no real earliest-finish signal to choose by, and it falls back
    to ascending pool_queue_lengths instead of always keeping whichever
    pool was tried first."""
    ctx = make_context(
        predecessor_chain_unknown=True,
        upstream_input_available=False,
        position_sequence=2,
    )
    calendar = build_machine_calendar(WEEKDAY_HOURS, None, {})
    now = datetime.combine(MONDAY, datetime.min.time())
    calendars = {1: calendar, 2: calendar}
    pool_machine_ids = {10: [1], 20: [2]}
    pool_queue_lengths = {10: 5, 20: 0}

    result = resolve_best_pool(
        ctx, [10, 20], pool_machine_ids, {1: None, 2: None}, calendars, now, pool_queue_lengths
    )

    assert result is not None
    best_pool_id, _, _ = result
    assert best_pool_id == 20
