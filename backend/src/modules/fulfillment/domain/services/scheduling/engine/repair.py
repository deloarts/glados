"""The constructive engine's repair mode: it dates every order of a snapshot
in one pass over what each order waits on, and keeps every machine's
sequence.

An order waits on the order before it on its machine and, unless it is
paused, running or keeps its window, on every order of its lot's earlier
open positions. Placing the orders in that order means each one reads its
predecessors' final ends, so refresh_predecessor_readiness gives it its
settled readiness in one pass. Each order is placed with the placement rules
of walk_rules.py, and the orders on a wait cycle are taken out first and
come back undated.

A paused, running or kept order is dated from its machine alone, before its
chain is known, and gets its flags from the final readiness once every
order is placed. The window a running or pinned order keeps is an obstacle
on its machine, not a step of its cursor: the other orders keep their
sequence and are placed in the time before it where they fit whole and
after it where they do not, so a pin far ahead leaves the time before it
usable.

The orders whose waits are placed form one ready queue across every machine
and the manual work: each machine's next order and every ready manual
order. It hands out kept windows first, then committed orders, then the
earliest start, then the lot's priority, the target date and the order id. Without people the order
of the queue changes no date, since each machine keeps its sequence and its
own cursor, but it is the order in which people's minutes are drawn.

Pool orders go to the members only while no machine's next order and no
manual order is ready, so a member's dedicated orders keep going first
wherever they can, and the pools merge by earliest finish as in the walk.
A pool hands over its first ready order in its sequence. That way no wait
blocks the run: where a dedicated order waits, through its chain, on a pool
order, the pool order is placed first against the members' current cursors
and the dedicated order follows, where the walk would have to repeat passes
and may move the pool order to another member or never settle.

With people (repair_schedule_with_people), each queued order is placed by
its phases against its machine and the minutes of the people qualified for
its steps (people.py, people_run.py), in the order the ready queue hands the
orders out, and every kept window draws its people's minutes before
anything else. The ready queue's key stays the same: the earliest start the
machine and the chain allow, before people.
"""

import heapq
from collections.abc import Callable
from collections.abc import Mapping
from collections.abc import Sequence
from dataclasses import dataclass
from dataclasses import field
from dataclasses import replace
from datetime import UTC
from datetime import date
from datetime import datetime

from src.modules.fulfillment.domain.services.scheduling.chain_cycles import cycle_blocked_order_ids
from src.modules.fulfillment.domain.services.scheduling.engine.people import CREW_OVERLOAD
from src.modules.fulfillment.domain.services.scheduling.engine.people import NO_CREW_HOURS
from src.modules.fulfillment.domain.services.scheduling.engine.people import PeopleRecord
from src.modules.fulfillment.domain.services.scheduling.engine.people_run import PeopleRun
from src.modules.fulfillment.domain.services.scheduling.engine.people_run import PhasedResult
from src.modules.fulfillment.domain.services.scheduling.engine.planning import EnginePlanning
from src.modules.fulfillment.domain.services.scheduling.engine.planning import priority_rank
from src.modules.fulfillment.domain.services.scheduling.engine.snapshot import EngineSnapshot
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import MachineCalendar
from src.modules.fulfillment.domain.services.scheduling.schedule_result import ScheduleWalkResult
from src.modules.fulfillment.domain.services.scheduling.schedule_result import (
    placed_end_moments_by_position,
)
from src.modules.fulfillment.domain.services.scheduling.schedule_result import (
    placed_ends_by_position,
)
from src.modules.fulfillment.domain.services.scheduling.walk_context import OrderSchedulingContext
from src.modules.fulfillment.domain.services.scheduling.walk_context import ScheduledOrder
from src.modules.fulfillment.domain.services.scheduling.walk_context import (
    refresh_predecessor_readiness,
)
from src.modules.fulfillment.domain.services.scheduling.walk_context import (
    resolve_external_forecasts,
)
from src.modules.fulfillment.domain.services.scheduling.walk_rules import KeptWindow
from src.modules.fulfillment.domain.services.scheduling.walk_rules import QueuePlacement
from src.modules.fulfillment.domain.services.scheduling.walk_rules import best_member_placement
from src.modules.fulfillment.domain.services.scheduling.walk_rules import is_running_order
from src.modules.fulfillment.domain.services.scheduling.walk_rules import keeps_its_dates
from src.modules.fulfillment.domain.services.scheduling.walk_rules import kept_window_of
from src.modules.fulfillment.domain.services.scheduling.walk_rules import place_on_queue
from src.modules.fulfillment.domain.services.scheduling.walk_rules import placement_conflicts
from src.modules.fulfillment.domain.services.scheduling.walk_rules import pool_finish_order
from src.modules.fulfillment.domain.services.scheduling.walk_rules import schedule_unassigned_orders
from src.modules.fulfillment.domain.services.scheduling.walk_rules import static_order_conflicts
from src.modules.fulfillment.domain.services.scheduling.walk_rules import (
    with_waiting_and_target_flags,
)
from src.modules.fulfillment.domain.value_objects.schedule_conflict import ScheduleConflictReason

# The engine's name and version on a stored plan.
CONSTRUCTIVE_ENGINE = "constructive"
CONSTRUCTIVE_ENGINE_VERSION = "4"

# An order the queue cannot date sorts behind every dated one.
_LATEST = datetime.max.replace(tzinfo=UTC)


class EngineError(Exception):
    """The engine could not date the snapshot. The caller keeps the walk's
    result and records the failure."""


class EngineDeadlockError(EngineError):
    """Every order left waits on another order left. The ready queue and the
    pool rule leave no such wait once the wait cycles are taken out, so this
    marks a broken invariant rather than a shop the engine cannot date."""

    def __init__(self, order_ids: Sequence[int]) -> None:
        self.order_ids = tuple(order_ids)
        super().__init__(f"no order is ready to place; waiting: {list(self.order_ids)}")


class EngineTimeBudgetError(EngineError):
    """The run used up its time budget before every order was placed."""


def _tier(ctx: OrderSchedulingContext) -> int:
    """The first part of the ready queue's key: kept windows, then committed
    orders, then the rest, so a commitment draws people's minutes before
    any provisional order does."""
    if keeps_its_dates(ctx):
        return 0
    return 1 if ctx.committed else 2


@dataclass(frozen=True)
class EngineRun:
    """A run with people: the dates in the walk's shape, and the record of
    every order's phases and draws."""

    result: ScheduleWalkResult
    people: PeopleRecord


def repair_schedule(
    snapshot: EngineSnapshot, *, should_stop: Callable[[], bool] | None = None
) -> ScheduleWalkResult:
    """Dates every order of the snapshot and keeps every machine's sequence,
    without people. The result has the walk's shape, so its readers take
    either. `should_stop` is asked between placements and ends the run with
    EngineTimeBudgetError once it answers True."""
    return _repair(snapshot, should_stop, people=False).result


def repair_schedule_with_people(
    snapshot: EngineSnapshot, *, should_stop: Callable[[], bool] | None = None
) -> EngineRun:
    """Dates every order as repair_schedule does, with each queued order's
    phases drawing the minutes of its people, each machine's plannable share
    stretching its orders, and unattended processing running in the
    machine's unattended hours too. A snapshot without planning inputs is
    dated without people."""
    return _repair(snapshot, should_stop, people=True)


def _repair(
    snapshot: EngineSnapshot, should_stop: Callable[[], bool] | None, *, people: bool
) -> EngineRun:
    for machine_id in snapshot.machine_queues:
        if machine_id not in snapshot.machine_calendars:
            raise ValueError(f"machine {machine_id} has orders queued but no calendar")
    every_context = snapshot.contexts()
    blocked = cycle_blocked_order_ids(
        {key: list(queue) for key, queue in snapshot.machine_queues.items()}, every_context
    )
    run = _Repair(
        machine_queues={
            key: [ctx for ctx in queue if ctx.order_id not in blocked]
            for key, queue in snapshot.machine_queues.items()
        },
        machine_calendars=snapshot.machine_calendars,
        pool_queues={
            key: [ctx for ctx in queue if ctx.order_id not in blocked]
            for key, queue in snapshot.pool_queues.items()
        },
        pool_members=snapshot.pool_members,
        manual_queue=[ctx for ctx in snapshot.manual_queue if ctx.order_id not in blocked],
        manual_calendar=snapshot.manual_calendar,
        # Placed as orders without a queue, which get no dates, so their
        # positions read as undated and the later steps of their lots wait.
        unassigned=[
            *snapshot.unassigned,
            *(ctx for ctx in every_context if ctx.order_id in blocked),
        ],
        now=snapshot.now,
        should_stop=should_stop,
        planning=snapshot.planning,
        people=PeopleRun(
            snapshot.planning, snapshot.machine_calendars, snapshot.manual_calendar, snapshot.now
        )
        if people and snapshot.planning is not None
        else None,
    )
    result = run.result()
    record = run.people_record()
    return EngineRun(_with_cycle_orders(result, blocked, snapshot) if blocked else result, record)


@dataclass
class _Slot:
    """Where an order was placed and against which cursors, so an order
    dated before its chain was known can be placed again with its final
    readiness for its flags."""

    kind: str  # "machine", "manual", "pool" or "unassigned"
    key: int | None = None
    cursor: datetime | None = None
    previous_order_id: int | None = None
    member_cursors: dict[int, datetime | None] = field(default_factory=dict)
    member_previous_ids: dict[int, int | None] = field(default_factory=dict)


class _Repair:
    """One repair run over queues without wait cycles."""

    def __init__(
        self,
        *,
        machine_queues: dict[int, list[OrderSchedulingContext]],
        machine_calendars: Mapping[int, MachineCalendar],
        pool_queues: dict[int, list[OrderSchedulingContext]],
        pool_members: Mapping[int, Sequence[int]],
        manual_queue: list[OrderSchedulingContext],
        manual_calendar: MachineCalendar,
        unassigned: list[OrderSchedulingContext],
        now: datetime,
        should_stop: Callable[[], bool] | None,
        planning: EnginePlanning | None = None,
        people: PeopleRun | None = None,
    ) -> None:
        self._now = now
        self._should_stop = should_stop
        self._planning = planning
        self._people = people
        # A pool order's trial with people, kept until its pool commits it.
        self._pool_trials: dict[int, PhasedResult] = {}
        self._calendars = machine_calendars
        self._manual_calendar = manual_calendar
        self._queues = {
            key: sorted(
                queue,
                key=lambda o: (
                    not is_running_order(o),
                    not o.lot_released,
                    o.queue_sequence,
                    o.order_id,
                ),
            )
            for key, queue in machine_queues.items()
        }
        self._next = dict.fromkeys(self._queues, 0)
        self._cursors: dict[int, datetime | None] = dict.fromkeys(sorted(machine_calendars))
        self._cursor_ids: dict[int, int | None] = dict.fromkeys(sorted(machine_calendars))
        self._pool_queues = pool_queues
        self._member_calendars = {
            pool_id: {
                member: machine_calendars[member]
                for member in pool_members.get(pool_id, [])
                if member in machine_calendars
            }
            for pool_id in pool_queues
        }
        self._pool_orders = {
            pool_id: sorted(queue, key=lambda o: (not o.lot_released, o.queue_sequence, o.order_id))
            for pool_id, queue in pool_queues.items()
            if self._member_calendars[pool_id]
        }
        self._pool_placed: dict[int, list[int]] = {pool_id: [] for pool_id in pool_queues}
        self._manual = sorted(manual_queue, key=lambda o: o.order_id)
        self._unassigned = unassigned

        self._contexts = [
            *(ctx for queue in machine_queues.values() for ctx in queue),
            *(ctx for queue in pool_queues.values() for ctx in queue),
            *manual_queue,
            *unassigned,
        ]
        self._by_id = {ctx.order_id: ctx for ctx in self._contexts}
        self._position_orders: dict[int, list[OrderSchedulingContext]] = {}
        for ctx in self._contexts:
            if ctx.lot_position_id is not None:
                self._position_orders.setdefault(ctx.lot_position_id, []).append(ctx)
        # Every machine's kept windows, which its other orders are placed
        # around.
        self._kept: dict[int, list[KeptWindow]] = {}
        self._known = self._known_up_front()
        self._left = {
            pid: sum(1 for ctx in orders if ctx.order_id not in self._known)
            for pid, orders in self._position_orders.items()
        }
        self._ready_day: dict[int, date | None] = {}
        self._ready_moment: dict[int, datetime | None] = {}
        self._placed: dict[int, ScheduledOrder] = {}
        self._slots: dict[int, _Slot] = {}

        self._machine_of = {
            ctx.order_id: machine_id for machine_id, queue in self._queues.items() for ctx in queue
        }
        self._manual_ids = {ctx.order_id for ctx in self._manual}
        # The machine and manual orders that wait on each position, offered to
        # the ready queue once it settles.
        self._dependents: dict[int, list[OrderSchedulingContext]] = {}
        for ctx in [*(c for q in self._queues.values() for c in q), *self._manual]:
            for predecessor in ctx.predecessor_positions:
                self._dependents.setdefault(predecessor.position_id, []).append(ctx)
        self._heap: list[tuple[tuple[int, datetime, int, date, int], int | None]] = []
        self._queued: set[int] = set()
        for position_id, left in self._left.items():
            if left == 0:
                self._settle_position(position_id)

    def _known_up_front(self) -> dict[int, ScheduledOrder]:
        """The dates of every order that are known before anything is placed:
        an order without a queue has none, and a paused, running or kept
        order has the same dates whatever its machine's cursor. Their
        positions settle from these, so an order never waits for one that its
        machine happens to queue behind it. The windows they keep on a
        machine, a pool order's on the member it goes to, are that machine's
        kept windows."""
        known: dict[int, ScheduledOrder] = {
            ctx.order_id: ScheduledOrder(ctx.order_id, None, None, []) for ctx in self._unassigned
        }
        kept: list[tuple[OrderSchedulingContext, int | None, QueuePlacement]] = []
        for machine_id, queue in self._queues.items():
            for ctx in queue:
                if keeps_its_dates(ctx):
                    placement = place_on_queue(ctx, None, self._calendars[machine_id], self._now)
                    known[ctx.order_id] = _dates(ctx, placement)
                    kept.append((ctx, machine_id, placement))
        for ctx in self._manual:
            if keeps_its_dates(ctx):
                placement = place_on_queue(ctx, None, self._manual_calendar, self._now)
                known[ctx.order_id] = _dates(ctx, placement)
                kept.append((ctx, None, placement))
        for pool_id, queue in self._pool_queues.items():
            members = self._member_calendars[pool_id]
            for ctx in queue:
                if not members:
                    known[ctx.order_id] = ScheduledOrder(ctx.order_id, None, None, [])
                elif keeps_its_dates(ctx):
                    member_id, trial = best_member_placement(
                        ctx, members, dict.fromkeys(members), self._now
                    )
                    assert trial is not None
                    known[ctx.order_id] = _dates(ctx, trial)
                    kept.append((ctx, member_id, trial))
        for ctx, kept_on, placement in kept:
            window = kept_window_of(ctx.order_id, placement)
            if kept_on is not None and window is not None:
                self._kept.setdefault(kept_on, []).append(window)
        if self._people is not None:
            for ctx, kept_on, placement in sorted(
                kept, key=lambda k: (k[2].planned_start or _LATEST, k[0].order_id)
            ):
                self._people.account(ctx, kept_on, placement.planned_start, placement.planned_end)
        return known

    def _kept_on(self, machine_id: int | None) -> Sequence[KeptWindow]:
        return self._kept.get(machine_id, ()) if machine_id is not None else ()

    def people_record(self) -> PeopleRecord:
        if self._people is None:
            return PeopleRecord({}, frozenset())
        return self._people.record()

    def _people_flags(self, order_id: int) -> list[str]:
        """The engine's own flags of an order: a kept window short of
        people, or a phase that found none."""
        if self._people is None:
            return []
        record = self._people.record_of(order_id)
        if self._people.lacks_crew_hours(order_id):
            return [NO_CREW_HOURS]
        if record is not None and record.kept and record.overload_minutes > 0:
            return [CREW_OVERLOAD]
        return []

    # ── the pass ────────────────────────────────────────────────────────

    def result(self) -> ScheduleWalkResult:
        for ctx in self._unassigned:
            self._commit(ctx, ScheduledOrder(ctx.order_id, None, None, []), _Slot("unassigned"))
        for pool_id, queue in self._pool_queues.items():
            if not self._member_calendars[pool_id]:
                for ctx in queue:
                    slot = _Slot("unassigned", pool_id)
                    self._commit(ctx, ScheduledOrder(ctx.order_id, None, None, []), slot)
        for machine_id in sorted(self._queues):
            self._offer_head(machine_id)
        for ctx in self._manual:
            self._offer(ctx)
        while len(self._placed) < len(self._by_id):
            if self._should_stop is not None and self._should_stop():
                raise EngineTimeBudgetError("the engine ran out of its time budget")
            if self._heap:
                self._place_next()
                continue
            if self._merge_pool_round():
                continue
            waiting = sorted(set(self._by_id) - set(self._placed))
            raise EngineDeadlockError(waiting)
        self._finalize()
        return self._assemble()

    def _ready(self, ctx: OrderSchedulingContext) -> bool:
        """Whether every order the context's dates wait on is placed."""
        # The walk reads no chain for these either (refresh_predecessor_readiness).
        if keeps_its_dates(ctx) or ctx.position_sequence <= 1:
            return True
        return all(self._left.get(p.position_id, 0) == 0 for p in ctx.predecessor_positions)

    def _readiness(self, ctx: OrderSchedulingContext) -> OrderSchedulingContext:
        """The context with its readiness from the placed ends of its earlier
        positions, which are all placed once _ready says so."""
        return refresh_predecessor_readiness(ctx, self._ready_day, self._ready_moment)

    # ── the ready queue ─────────────────────────────────────────────────

    def _offer(self, ctx: OrderSchedulingContext) -> None:
        """Puts a machine's next order or a manual order on the ready queue
        once every order it waits on is placed."""
        order_id = ctx.order_id
        if order_id in self._queued or order_id in self._placed or not self._ready(ctx):
            return
        if order_id in self._manual_ids:
            self._push(ctx, None, self._manual_calendar, None)
            return
        machine_id = self._machine_of.get(order_id)
        if machine_id is None:
            return
        queue = self._queues[machine_id]
        head = self._next[machine_id]
        if head < len(queue) and queue[head].order_id == order_id:
            self._push(ctx, machine_id, self._calendars[machine_id], self._cursors[machine_id])

    def _offer_head(self, machine_id: int) -> None:
        queue = self._queues[machine_id]
        if self._next[machine_id] < len(queue):
            self._offer(queue[self._next[machine_id]])

    def _push(
        self,
        ctx: OrderSchedulingContext,
        machine_id: int | None,
        calendar: MachineCalendar,
        cursor: datetime | None,
    ) -> None:
        """Queues the order under its key. The trial start stays right until
        the order is placed: only the order itself moves its machine's cursor,
        since pools merge only while the queue is empty."""
        trial = place_on_queue(
            self._readiness(ctx), cursor, calendar, self._now, self._kept_on(machine_id)
        )
        key = (
            _tier(ctx),
            trial.planned_start or _LATEST,
            priority_rank(self._planning, ctx.order_id),
            ctx.target_date or date.max,
            ctx.order_id,
        )
        heapq.heappush(self._heap, (key, machine_id))
        self._queued.add(ctx.order_id)

    def _place_next(self) -> None:
        key, machine_id = heapq.heappop(self._heap)
        ctx = self._by_id[key[-1]]
        self._queued.discard(ctx.order_id)
        if machine_id is None:
            self._commit(ctx, self._manual_order(self._readiness(ctx)), _Slot("manual"))
            return
        self._place_on_machine(machine_id, ctx)
        self._next[machine_id] += 1
        self._offer_head(machine_id)

    def _place_on_machine(self, machine_id: int, ctx: OrderSchedulingContext) -> None:
        cursor = self._cursors[machine_id]
        slot = _Slot("machine", machine_id, cursor, self._cursor_ids[machine_id])
        scheduled, placement = self._machine_order(self._readiness(ctx), slot)
        if placement.next_cursor != cursor:
            self._cursor_ids[machine_id] = ctx.order_id
        self._cursors[machine_id] = placement.next_cursor
        self._commit(ctx, scheduled, slot)

    def _merge_pool_round(self) -> bool:
        """One round of the walk's earliest-finish merge over the pools with
        a ready order, each pool offering its first ready order in sequence:
        every undated one is committed at once, otherwise the single earliest
        finish, ties broken by pool id and member id."""
        trials: dict[int, tuple[OrderSchedulingContext, int, QueuePlacement]] = {}
        self._pool_trials.clear()
        for pool_id, orders in self._pool_orders.items():
            ctx = next(
                (o for o in orders if o.order_id not in self._placed and self._ready(o)), None
            )
            if ctx is None:
                continue
            ready = self._readiness(ctx)
            if self._people is not None and not keeps_its_dates(ctx):
                member_id, phased = self._people.best_member(
                    ready, self._member_calendars[pool_id], self._cursors, self._kept
                )
                self._pool_trials[ctx.order_id] = phased
                trials[pool_id] = (ctx, member_id, phased.placement)
                continue
            found_id, placement = best_member_placement(
                ready, self._member_calendars[pool_id], self._cursors, self._now, self._kept
            )
            assert found_id is not None and placement is not None
            trials[pool_id] = (ctx, found_id, placement)
        if not trials:
            return False
        dateless = [
            pid for pid, (_, _, placement) in trials.items() if placement.planned_end is None
        ]
        for pool_id in dateless or [
            min(trials, key=lambda pid: pool_finish_order(pid, trials[pid]))
        ]:
            ctx, member_id, placement = trials[pool_id]
            self._commit_pool_order(pool_id, ctx, member_id, placement)
        return True

    def _commit_pool_order(
        self,
        pool_id: int,
        ctx: OrderSchedulingContext,
        member_id: int,
        placement: QueuePlacement,
    ) -> None:
        members = self._member_calendars[pool_id]
        slot = _Slot(
            "pool",
            pool_id,
            member_cursors={member: self._cursors[member] for member in members},
            member_previous_ids={member: self._cursor_ids.get(member) for member in members},
        )
        phased = self._pool_trials.pop(ctx.order_id, None)
        if self._people is not None and phased is not None:
            self._people.keep(ctx, phased)
        scheduled = self._pool_order(self._readiness(ctx), member_id, placement, slot)
        if placement.planned_end is not None:
            if placement.next_cursor != self._cursors.get(member_id):
                self._cursor_ids[member_id] = ctx.order_id
            self._cursors[member_id] = placement.next_cursor
        self._pool_placed[pool_id].append(ctx.order_id)
        self._commit(ctx, scheduled, slot)

    def _commit(self, ctx: OrderSchedulingContext, scheduled: ScheduledOrder, slot: _Slot) -> None:
        self._placed[ctx.order_id] = scheduled
        self._slots[ctx.order_id] = slot
        position_id = ctx.lot_position_id
        if position_id is None or ctx.order_id in self._known:
            return
        self._left[position_id] -= 1
        if self._left[position_id] == 0:
            self._settle_position(position_id)

    def _settle_position(self, position_id: int) -> None:
        """A position whose orders all have their dates: its ready day and
        moment, computed by the walk's own functions over its orders."""
        contexts = self._position_orders[position_id]
        placed = ScheduleWalkResult(
            by_machine={},
            by_pool={},
            manual=[
                self._known.get(ctx.order_id) or self._placed[ctx.order_id] for ctx in contexts
            ],
            unassigned=[],
            machine_cursors={},
        )
        self._ready_day[position_id] = placed_ends_by_position(contexts, placed)[position_id]
        self._ready_moment[position_id] = placed_end_moments_by_position(contexts, placed)[
            position_id
        ]
        for ctx in self._dependents.get(position_id, []):
            self._offer(ctx)

    # ── one order, as the walk's loops place it ─────────────────────────

    def _machine_order(
        self, ctx: OrderSchedulingContext, slot: _Slot
    ) -> tuple[ScheduledOrder, QueuePlacement]:
        assert slot.key is not None
        kept = self._kept_on(slot.key)
        if self._people is not None and not keeps_its_dates(ctx):
            placement = self._people.place(ctx, slot.key, slot.cursor, kept=kept).placement
        else:
            placement = place_on_queue(ctx, slot.cursor, self._calendars[slot.key], self._now, kept)
        reason = placement.reason
        # An order moved behind a kept window already names that order.
        if reason is not None and reason.kind == "queue" and reason.previous_order_id is None:
            reason = replace(reason, previous_order_id=slot.previous_order_id)
        conflicts = with_waiting_and_target_flags(
            static_order_conflicts(ctx), ctx, placement.planned_end, self._now
        )
        conflicts += placement_conflicts(placement) + self._people_flags(ctx.order_id)
        scheduled = ScheduledOrder(
            ctx.order_id, placement.planned_start, placement.planned_end, conflicts, reason=reason
        )
        return scheduled, placement

    def _manual_order(self, ctx: OrderSchedulingContext) -> ScheduledOrder:
        if self._people is not None and not keeps_its_dates(ctx):
            placement = self._people.place(ctx, None, None).placement
        else:
            placement = place_on_queue(ctx, None, self._manual_calendar, self._now)
        conflicts = with_waiting_and_target_flags(
            static_order_conflicts(ctx), ctx, placement.planned_end, self._now
        )
        conflicts += placement_conflicts(placement) + self._people_flags(ctx.order_id)
        return ScheduledOrder(
            ctx.order_id,
            placement.planned_start,
            placement.planned_end,
            conflicts,
            reason=placement.reason,
        )

    def _pool_order(
        self,
        ctx: OrderSchedulingContext,
        member_id: int,
        placement: QueuePlacement,
        slot: _Slot,
    ) -> ScheduledOrder:
        if placement.planned_end is None:
            conflicts = with_waiting_and_target_flags(
                static_order_conflicts(ctx), ctx, None, self._now
            )
            conflicts += placement_conflicts(placement) + self._people_flags(ctx.order_id)
            return ScheduledOrder(ctx.order_id, None, None, conflicts, None)
        conflicts = with_waiting_and_target_flags(
            static_order_conflicts(ctx), ctx, placement.planned_end, self._now
        )
        conflicts += placement_conflicts(placement) + self._people_flags(ctx.order_id)
        reason = placement.reason
        if reason is not None and reason.kind == "queue" and reason.previous_order_id is None:
            reason = replace(reason, previous_order_id=slot.member_previous_ids.get(member_id))
        return ScheduledOrder(
            ctx.order_id,
            placement.planned_start,
            placement.planned_end,
            conflicts,
            member_id,
            reason=reason,
        )

    # ── the flags of orders dated before their chain was known ──────────

    def _finalize(self) -> None:
        """Places every order whose dates did not wait on its chain again
        with its final readiness, for the flags; its dates stay the same,
        since they never depended on the chain."""
        for order_id, slot in self._slots.items():
            ctx = self._by_id[order_id]
            if slot.kind == "unassigned":
                self._placed[order_id] = schedule_unassigned_orders([self._readiness(ctx)])[0]
                continue
            if not keeps_its_dates(ctx):
                continue
            final = self._readiness(ctx)
            before = self._placed[order_id]
            if slot.kind == "machine":
                after, _placement = self._machine_order(final, slot)
            elif slot.kind == "manual":
                after = self._manual_order(final)
            else:
                assert slot.key is not None
                member_id, placement = best_member_placement(
                    final,
                    self._member_calendars[slot.key],
                    slot.member_cursors,
                    self._now,
                    self._kept,
                )
                assert member_id is not None and placement is not None
                after = self._pool_order(final, member_id, placement, slot)
            if not (_same_dates(after, before) and _same_dates(after, self._known[order_id])):
                raise EngineError(f"order {order_id} changed its kept dates on its flags")
            self._placed[order_id] = after

    def _assemble(self) -> ScheduleWalkResult:
        by_machine = {
            machine_id: [self._placed[ctx.order_id] for ctx in self._queues.get(machine_id, [])]
            for machine_id in sorted(self._calendars)
        }
        by_pool = {
            pool_id: [self._placed[order_id] for order_id in self._pool_placed[pool_id]]
            if self._member_calendars[pool_id]
            else [self._placed[ctx.order_id] for ctx in queue]
            for pool_id, queue in self._pool_queues.items()
        }
        result = ScheduleWalkResult(
            by_machine=by_machine,
            by_pool=by_pool,
            manual=[self._placed[ctx.order_id] for ctx in self._manual],
            unassigned=[self._placed[ctx.order_id] for ctx in self._unassigned],
            machine_cursors=dict(self._cursors),
        )
        return replace(
            result,
            external_forecasts=resolve_external_forecasts(self._contexts, self._ready_day),
        )


def _dates(ctx: OrderSchedulingContext, placement: QueuePlacement) -> ScheduledOrder:
    return ScheduledOrder(ctx.order_id, placement.planned_start, placement.planned_end, [])


def _same_dates(a: ScheduledOrder, b: ScheduledOrder) -> bool:
    return (a.planned_start, a.planned_end) == (b.planned_start, b.planned_end)


def _cycle_placements(
    queue: Sequence[OrderSchedulingContext], blocked: frozenset[int]
) -> list[ScheduledOrder]:
    return [
        ScheduledOrder(
            ctx.order_id,
            None,
            None,
            [*static_order_conflicts(ctx), ScheduleConflictReason.CHAIN_CYCLE.value],
        )
        for ctx in queue
        if ctx.order_id in blocked
    ]


def _with_cycle_orders(
    result: ScheduleWalkResult, blocked: frozenset[int], snapshot: EngineSnapshot
) -> ScheduleWalkResult:
    """The result with every cycle-blocked order back in its queue, undated
    and flagged, as the walk returns them."""
    by_machine = {key: list(orders) for key, orders in result.by_machine.items()}
    for key, queue in snapshot.machine_queues.items():
        by_machine.setdefault(key, []).extend(_cycle_placements(queue, blocked))
    by_pool = {key: list(orders) for key, orders in result.by_pool.items()}
    for key, queue in snapshot.pool_queues.items():
        by_pool.setdefault(key, []).extend(_cycle_placements(queue, blocked))
    return replace(
        result,
        by_machine=by_machine,
        by_pool=by_pool,
        manual=[*result.manual, *_cycle_placements(snapshot.manual_queue, blocked)],
        unassigned=[
            *(s for s in result.unassigned if s.order_id not in blocked),
            *_cycle_placements(snapshot.unassigned, blocked),
        ],
    )
