"""
The write protocol of a planned set of queues, used by the confirm of an
Auto-Plan draft.

A plan is computed without a lock on copies of the orders read, so the
queues may change before it is written. The write locks every queue the
plan may write, in the one sorted order of queue_scope_locks, reads the
orders of those queues again, locks the queued ones and compares each queue
with the queue as the plan read it. When any queue changed, nothing is
written, so a start, a pin or a new order that committed meanwhile is never
overwritten and never collides with a planned queue place. A write that
lost a race with another transaction is rolled back and written once more.

QueuePlan holds everything the write reads and nothing else, as plain
values, so a draft can keep it as JSON and a later request can write it.
"""

import asyncio
import random
from collections.abc import Callable
from collections.abc import Iterable
from collections.abc import Mapping
from copy import copy
from dataclasses import dataclass

from src.modules.fulfillment.application.dto.production_schedule_dto import AutoPlanSkippedOrder
from src.modules.fulfillment.application.services.planned_window import drop_planned_window
from src.modules.fulfillment.application.services.queue_scope_locks import QueueScope
from src.modules.fulfillment.application.services.queue_scope_locks import queue_scope_key
from src.modules.fulfillment.domain.entities.production_order import ProductionOrder
from src.modules.fulfillment.domain.value_objects.auto_plan_skip_reason import AutoPlanSkipReason
from src.modules.fulfillment.domain.value_objects.production_status import ProductionOrderStatus
from src.modules.fulfillment.ports.outbound.repositories.production_machine_repository import (
    IProductionMachineRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_order_repository import (
    IProductionOrderRepository,
)
from src.modules.platform.domain.exceptions import ConcurrentModificationError
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork

# The pause before the write runs once more after a lost race.
RETRY_DELAY_SECONDS = (0.05, 0.25)

# What a queue's plan depends on, per order of the queue: its id, status,
# pin, queue place and commitment. An order whose entry changes, or one that
# enters or leaves the queue, makes the queue's plan stale, so another
# planner's extension, uncommit or amendment is never overwritten.
QueueEntry = tuple[int, str, bool, int | None, int | None, int, int | None]


def never_retry(_exc: BaseException) -> bool:
    return False


def queue_entries(orders: Iterable[ProductionOrder]) -> frozenset[QueueEntry]:
    return frozenset(
        (
            o.id,
            o.status,
            o.pinned,
            o.machine_id,
            o.machine_pool_id,
            o.queue_sequence,
            o.committed_plan_id,
        )
        for o in orders
    )


def _by_queue(entries: Iterable[QueueEntry]) -> dict[QueueScope, frozenset[QueueEntry]]:
    queues: dict[QueueScope, set[QueueEntry]] = {}
    for entry in entries:
        queues.setdefault(queue_scope_key(entry[3], entry[4]), set()).add(entry)
    return {scope: frozenset(queue) for scope, queue in queues.items()}


@dataclass(frozen=True)
class PlannedPlacement:
    """Where the plan puts one order: its queue, its place and its pin, and
    the order's lot and item to name it when its placement is dropped."""

    order_id: int
    production_order_number: str
    lot_number: str
    made_item_part_number: str
    made_item_revision: str
    machine_id: int | None
    machine_pool_id: int | None
    queue_sequence: int
    pinned: bool


@dataclass(frozen=True)
class QueuePlan:
    """A plan as the write reads it. `read_entries` are the orders of every
    queue the plan read, as they were read. `placements` are the orders the
    plan places, in the order it placed them; `candidates` are every order
    it could have moved, placed or not, with the queue and the place each was
    read in. The next free places are the queues' counters after the plan,
    for an order that goes back into a queue a placement went into."""

    machine_ids: frozenset[int]
    pool_ids: frozenset[int]
    read_entries: frozenset[QueueEntry]
    placements: tuple[PlannedPlacement, ...]
    candidates: tuple[int, ...]
    candidate_origin: Mapping[int, QueueScope]
    candidate_original_sequence: Mapping[int, int]
    machine_next_sequence: Mapping[int, int]
    pool_next_sequence: Mapping[int, int]


@dataclass(frozen=True)
class Settlement:
    """What one attempt of the write writes: the orders with their new
    schedule fields, the placements it keeps, and the placements it drops
    because their queue changed while planning."""

    writes: list[ProductionOrder]
    kept: frozenset[int]
    changed: list[AutoPlanSkippedOrder]


def settle(plan: QueuePlan, current: Mapping[int, ProductionOrder]) -> Settlement:
    """Matches the plan against the queues as read again under their locks.
    A placement whose queue of origin or destination changed is dropped. An
    order the plan does not place, or whose placement was dropped, gets a
    queue place in the queue it was read in, unless that queue changed: a
    fresh one from the queue's counter when a kept placement went into the
    queue, since its old place may now belong to that placement, else the
    one it had. The orders written are copies of the rows read under the
    locks with only their schedule fields changed, so nothing the plan did
    not decide is written back."""
    read_queues = _by_queue(plan.read_entries)
    current_queues = _by_queue(queue_entries(current.values()))
    changed_scopes = {
        scope
        for scope in read_queues.keys() | current_queues.keys()
        if read_queues.get(scope) != current_queues.get(scope)
    }

    writes: list[ProductionOrder] = []
    kept: set[int] = set()
    changed: list[AutoPlanSkippedOrder] = []
    written_scopes: set[QueueScope] = set()
    for planned in plan.placements:
        order_id = planned.order_id
        target = queue_scope_key(planned.machine_id, planned.machine_pool_id)
        if plan.candidate_origin[order_id] in changed_scopes or target in changed_scopes:
            changed.append(
                AutoPlanSkippedOrder(
                    order_id=order_id,
                    production_order_number=planned.production_order_number,
                    lot_number=planned.lot_number,
                    made_item_part_number=planned.made_item_part_number,
                    made_item_revision=planned.made_item_revision,
                    reason=AutoPlanSkipReason.CHANGED_WHILE_PLANNING.value,
                )
            )
            continue
        row = copy(current[order_id])
        row.machine_id = planned.machine_id
        row.machine_pool_id = planned.machine_pool_id
        row.queue_sequence = planned.queue_sequence
        row.pinned = planned.pinned
        drop_planned_window(row)
        writes.append(row)
        kept.add(order_id)
        written_scopes.add(target)

    machine_next = dict(plan.machine_next_sequence)
    pool_next = dict(plan.pool_next_sequence)
    for order_id in plan.candidates:
        origin = plan.candidate_origin[order_id]
        if order_id in kept or origin in changed_scopes:
            continue
        machine_id, pool_id = origin
        if origin in written_scopes and machine_id is not None:
            sequence = machine_next[machine_id]
            machine_next[machine_id] = sequence + 1
        elif origin in written_scopes and pool_id is not None:
            sequence = pool_next[pool_id]
            pool_next[pool_id] = sequence + 1
        else:
            sequence = plan.candidate_original_sequence[order_id]
        row = copy(current[order_id])
        row.queue_sequence = sequence
        writes.append(row)
    return Settlement(writes=writes, kept=frozenset(kept), changed=changed)


class QueuePlanWriter:
    def __init__(
        self,
        order_repo: IProductionOrderRepository,
        machine_repo: IProductionMachineRepository,
        *,
        uow: IUnitOfWork,
        retryable: Callable[[BaseException], bool] = never_retry,
    ) -> None:
        """`retryable` tells a database error that lost a race, after which
        the write runs once more after a pause of RETRY_DELAY_SECONDS."""
        self._orders = order_repo
        self._machines = machine_repo
        self._uow = uow
        self._retryable = retryable

    async def _lock_queue_scopes(self, plan: QueuePlan) -> None:
        """Locks every scope a candidate might land in before the write reads
        its queues again, since queue_sequence uniqueness across transactions
        depends on it. Sorted order prevents deadlocks; every candidate scope
        is locked, the ones the plan leaves alone included, because a changed
        queue is only known after the locked read."""
        # The unassigned queue too, whose orders the plan loads and may assign.
        scopes = sorted(
            {(mid, None) for mid in plan.machine_ids}
            | {(None, pid) for pid in plan.pool_ids}
            | {(None, None)},
            key=lambda s: (s[0] is None, s[0] or 0, s[1] is None, s[1] or 0),
        )
        for machine_id, pool_id in scopes:
            await self._orders.lock_queue_scope(machine_id, pool_id)
        # The machines were read before their queue locks, and an archive
        # takes the same lock before it counts a machine's orders, so a
        # machine archived in between is only seen now.
        current = await self._machines.get_by_ids(sorted(plan.machine_ids))
        archived = sorted(m.internal_name for m in current if m.archived)
        if archived:
            raise ConcurrentModificationError(
                f"Machine {', '.join(archived)} was archived while Auto-Plan was preparing. "
                "Run Auto-Plan again."
            )

    async def _lock_queue_orders(self, plan: QueuePlan) -> dict[int, ProductionOrder]:
        """The live orders of every queue the plan may write, read again under
        the queue locks, which keep orders from entering these queues. The
        queued ones are locked and read once more, so a start, a cancel or a
        pin that committed before their lock is seen."""
        machine_scopes: list[int | None] = [*plan.machine_ids, None]
        loaded = await self._orders.get_live_by_machine_ids(machine_scopes)
        queued_ids = sorted(o.id for o in loaded if o.status == ProductionOrderStatus.QUEUED)
        if queued_ids:
            await self._orders.lock_for_update(queued_ids)
            loaded = await self._orders.get_live_by_machine_ids(machine_scopes)
        return {o.id: o for o in loaded}

    async def _write_once(self, plan: QueuePlan) -> Settlement:
        """One attempt. A plan with any placement whose queue changed writes
        nothing and rolls back, so its caller can plan again on the current
        queues."""
        await self._lock_queue_scopes(plan)
        settlement = settle(plan, await self._lock_queue_orders(plan))
        if settlement.changed:
            await self._uow.rollback()
            return settlement
        # Every order written is shifted to a disjoint negative queue_sequence
        # first, and every value written is unique within its scope, so the
        # rows can be written together in any order.
        await self._orders.shift_queue_sequence([o.id for o in settlement.writes])
        await self._orders.save_schedule(settlement.writes)
        await self._uow.commit()
        return settlement

    async def write(self, plan: QueuePlan) -> Settlement:
        """The write. A lost race rolls the attempt back and runs it once
        more after a short pause, matching the plan against the queues as
        they are then; a second lost race is raised."""
        for attempt in range(2):
            try:
                return await self._write_once(plan)
            except Exception as exc:
                if attempt or not self._retryable(exc):
                    raise
                await self._uow.rollback()
                log.warning("Auto-Plan lost a race while writing its plan and writes it once more.")
                await asyncio.sleep(random.uniform(*RETRY_DELAY_SECONDS))
        raise AssertionError("unreachable: the second attempt returns or raises")
