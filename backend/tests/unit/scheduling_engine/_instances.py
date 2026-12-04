"""
Generated scheduling instances for the engine's property tests: a few
machines with working weeks, lots whose positions run in sequence, each in
house with one or two orders on a machine, on a pool or as manual work, or
external work with a typed, an actual or no date at all. Orders are queued,
running (some resumed after a pause), paused, pinned or frozen, and may wait
for raw material or for parts from the step before. Each instance is an
EngineSnapshot, the input both the forward walk and the engine read.
"""

from dataclasses import dataclass
from dataclasses import replace
from datetime import UTC
from datetime import date
from datetime import datetime
from datetime import timedelta

from hypothesis import strategies as st

from src.modules.fulfillment.domain.services.scheduling import OrderSchedulingContext
from src.modules.fulfillment.domain.services.scheduling import PredecessorPosition
from src.modules.fulfillment.domain.services.scheduling import ScheduleWalkResult
from src.modules.fulfillment.domain.services.scheduling import build_machine_calendar
from src.modules.fulfillment.domain.services.scheduling import schedule_all_propagated
from src.modules.fulfillment.domain.services.scheduling.engine import EngineSnapshot
from src.modules.fulfillment.domain.value_objects.lot_status import LotPositionKind

# 2026-07-27 is a Monday; the instances start mid-morning that day.
NOW = datetime(2026, 7, 27, 10, 0, tzinfo=UTC)
MONDAY = date(2026, 7, 27)
WEEK = {0: 480, 1: 480, 2: 480, 3: 480, 4: 480, 5: 0, 6: 0}
LONG_WEEK = {0: 600, 1: 600, 2: 600, 3: 600, 4: 600, 5: 240, 6: 0}

_DAYS = st.integers(-2, 8).map(lambda d: MONDAY + timedelta(days=d))


@dataclass(frozen=True)
class _Position:
    position_id: int
    sequence: int
    kind: str
    wait_after: int
    stored_day: date | None
    external_ready_at: date | None = None
    typed_external_date: date | None = None
    lead_days: int | None = None


def _predecessor(position: _Position) -> PredecessorPosition:
    return PredecessorPosition(
        position_id=position.position_id,
        sequence=position.sequence,
        kind=position.kind,
        external_ready_at=position.external_ready_at,
        stored_internal_ready_at=position.stored_day,
        lead_days=position.lead_days,
        typed_external_date=position.typed_external_date,
        material_ready_at=None,
        wait_after_minutes=position.wait_after,
    )


def _position(draw: st.DrawFn, position_id: int, sequence: int, external: bool) -> _Position:
    if not external:
        return _Position(
            position_id=position_id,
            sequence=sequence,
            kind=LotPositionKind.INTERNAL.value,
            wait_after=draw(st.sampled_from([0, 0, 60, 1440])),
            stored_day=draw(st.none() | _DAYS),
        )
    typed = draw(st.none() | _DAYS)
    return _Position(
        position_id=position_id,
        sequence=sequence,
        kind=LotPositionKind.EXTERNAL.value,
        wait_after=0,
        stored_day=None,
        external_ready_at=draw(st.none() | st.just(typed)) if typed is not None else None,
        typed_external_date=typed,
        lead_days=draw(st.none() | st.integers(0, 5)),
    )


def _context(
    draw: st.DrawFn,
    *,
    order_id: int,
    queue_sequence: int,
    lot_id: int,
    position: _Position,
    earlier: tuple[PredecessorPosition, ...],
    place: str,
    pinned_allowed: bool,
    target_date: date | None,
    response_time_days: int,
    handoff_minutes: int,
) -> OrderSchedulingContext:
    kind = draw(st.sampled_from(["queued"] * 6 + ["running", "resumed", "paused", "kept"]))
    duration = draw(st.sampled_from([0, 30, 60, 150, 480, 900]))
    kept = kind == "kept" and pinned_allowed
    existing_start = NOW + timedelta(hours=draw(st.integers(-4, 60))) if kept else None
    actual_start = (
        NOW - timedelta(hours=draw(st.integers(1, 40))) if kind in ("running", "resumed") else None
    )
    resumed_at = (
        NOW - timedelta(hours=draw(st.integers(0, 1)))
        if kind == "resumed" and actual_start is not None
        else None
    )
    waiting = draw(st.sampled_from([True] * 5 + [False]))
    return OrderSchedulingContext(
        order_id=order_id,
        queue_sequence=queue_sequence,
        status={"running": "in_progress", "resumed": "in_progress", "paused": "paused"}.get(
            kind, "queued"
        ),
        pinned=kept and draw(st.booleans()),
        frozen=False,
        estimated_duration_minutes=duration,
        not_before=draw(st.none() | _DAYS),
        actual_start=actual_start,
        last_resumed_at=resumed_at,
        existing_planned_start=existing_start,
        existing_planned_end=existing_start + timedelta(minutes=max(duration, 30))
        if existing_start is not None
        else None,
        predecessor_ready_at=None,
        material_ready_at=draw(st.none() | _DAYS) if position.sequence == 1 else None,
        target_date=target_date,
        capability_mismatch=False,
        uncategorized_step=False,
        position_not_fully_queued=False,
        time_estimate_source="measured",
        is_manual_step=place == "manual",
        upstream_input_available=waiting,
        position_sequence=position.sequence,
        machine_pool_id=1 if place == "pool" else None,
        lot_id=lot_id,
        lot_position_id=position.position_id,
        predecessor_positions=earlier,
        response_time_days=response_time_days,
        internal_handoff_minutes=handoff_minutes,
        wait_after_minutes=position.wait_after,
        quantity=10.0,
        pieces_processed=draw(st.sampled_from([0.0, 4.0])) if actual_start else 0.0,
        pieces_processed_at_resume=2.0 if resumed_at is not None else 0.0,
        minutes_per_piece=duration / 10,
        zone=UTC,
    )


@st.composite
def instances(
    draw: st.DrawFn,
    *,
    pools: bool = False,
    pinned: bool = True,
    manual: bool = True,
    max_lots: int = 4,
) -> EngineSnapshot:
    """One snapshot. `pools` adds a pool over the first two machines;
    `pinned` lets queued orders keep a window, pinned or frozen."""
    machines = draw(st.integers(1, 3))
    response_time_days = draw(st.sampled_from([0, 0, 1, 2]))
    handoff_minutes = draw(st.sampled_from([0, 0, 30]))
    places = (
        ["machine"] + (["pool"] if pools and machines >= 2 else []) + (["manual"] if manual else [])
    )
    placed: list[tuple[str, int, OrderSchedulingContext]] = []
    next_order, next_position = 1, 1
    order_count = 0
    plans: list[tuple[int, list[_Position], date | None]] = []
    for lot_id in range(1, draw(st.integers(1, max_lots)) + 1):
        positions = []
        for sequence in range(1, draw(st.integers(1, 4)) + 1):
            external = sequence > 1 and draw(st.sampled_from([False, False, False, True]))
            positions.append(_position(draw, next_position, sequence, external))
            next_position += 1
        plans.append((lot_id, positions, draw(st.none() | st.integers(0, 15))))
        order_count += sum(1 for p in positions if p.kind == LotPositionKind.INTERNAL.value) * 2
    queue_sequences = iter(draw(st.permutations(range(1, order_count + 1))))

    for lot_id, positions, target_days in plans:
        target = MONDAY + timedelta(days=target_days) if target_days is not None else None
        for position in positions:
            if position.kind != LotPositionKind.INTERNAL.value:
                continue
            earlier = tuple(_predecessor(p) for p in positions if p.sequence < position.sequence)
            for _ in range(draw(st.integers(1, 2))):
                place = draw(st.sampled_from(places))
                ctx = _context(
                    draw,
                    order_id=next_order,
                    queue_sequence=next(queue_sequences),
                    lot_id=lot_id,
                    position=position,
                    earlier=earlier,
                    place=place,
                    pinned_allowed=pinned,
                    target_date=target,
                    response_time_days=response_time_days,
                    handoff_minutes=handoff_minutes,
                )
                if ctx.existing_planned_start is not None and not ctx.pinned:
                    ctx = _frozen(ctx)
                placed.append((place, draw(st.integers(1, machines)), ctx))
                next_order += 1

    machine_queues: dict[int, list[OrderSchedulingContext]] = {}
    pool_queues: dict[int, list[OrderSchedulingContext]] = {}
    manual_queue: list[OrderSchedulingContext] = []
    for place, machine_id, ctx in placed:
        if place == "manual":
            manual_queue.append(ctx)
        elif place == "pool":
            pool_queues.setdefault(1, []).append(ctx)
        else:
            machine_queues.setdefault(machine_id, []).append(ctx)
    calendars = {
        machine_id: build_machine_calendar(
            WEEK, draw(st.sampled_from([None, LONG_WEEK])), {}, zone=UTC
        )
        for machine_id in range(1, machines + 1)
    }
    return EngineSnapshot(
        machine_queues=machine_queues,
        machine_calendars=calendars,
        pool_queues=pool_queues,
        pool_members={1: [1, 2]} if pool_queues else {},
        manual_queue=manual_queue,
        manual_calendar=build_machine_calendar(WEEK, None, {}, zone=UTC),
        unassigned=[],
        now=NOW,
    )


def _frozen(ctx: OrderSchedulingContext) -> OrderSchedulingContext:
    """A queued order inside the frozen window keeps its window unpinned."""
    return replace(ctx, frozen=ctx.status == "queued")


def walk(snapshot: EngineSnapshot) -> ScheduleWalkResult:
    """The forward walk over the snapshot, as the recompute runs it."""
    result, _passes = schedule_all_propagated(
        {key: list(queue) for key, queue in snapshot.machine_queues.items()},
        dict(snapshot.machine_calendars),
        {key: list(queue) for key, queue in snapshot.pool_queues.items()},
        {key: list(ids) for key, ids in snapshot.pool_members.items()},
        list(snapshot.manual_queue),
        snapshot.manual_calendar,
        list(snapshot.unassigned),
        snapshot.now,
    )
    return result


def placements(result: ScheduleWalkResult) -> dict[int, tuple[object, ...]]:
    """Every placement by order id, with where it sits and all it carries."""
    found: dict[int, tuple[object, ...]] = {}
    for key, orders in result.by_machine.items():
        for s in orders:
            found[s.order_id] = ("machine", key, s)
    for key, orders in result.by_pool.items():
        for s in orders:
            found[s.order_id] = ("pool", key, s)
    for s in result.manual:
        found[s.order_id] = ("manual", None, s)
    for s in result.unassigned:
        found[s.order_id] = ("unassigned", None, s)
    return found
