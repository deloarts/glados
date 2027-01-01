"""
Places a queued production order where a planner dropped it on the planning
board. A drop is binding, since the planner may know a deadline Glados does
not: on a machine, or on the manual lane for manual work, the order moves to
that queue, its window starts on the dropped day, it is pinned so the
scheduler never moves it, and it is committed for that day so the floor is
told at once. A drop on a day of an order whose lot is not released yet
releases the lot, since the planner decided its work goes to the floor
(lot_release.py). What Glados knows against the day shows as a conflict on the
order. A drop on a pool's lane gives the order back to the scheduler: it is
unpinned and its machine and window cleared, so the walk picks the member
and the day again; a committed order keeps its committed day, as after a
reassignment.

The window starts at the dropped day's first working moment, or now when
the day is today, and is laid on the target's calendar for the order's
estimated duration. A day before today, and a day with no working time
left, are refused rather than moved, because a drop the planner did not
make would not be binding. An order joining another queue goes to its end,
unless the request names a place no other order holds, which is how taking a
move back puts it where it was. Only a queued order moves: a running, paused
or finished one has its machine and its dates from the floor.

Both queues, the one the order leaves and the one it joins, are locked
first, then the order row through the request's lock plan, and the checks
run again on the order read under them (queue_scope_locks.py). Dropping
needs the rights reassigning and pinning need, and the right to commit the
plan, since a drop on a day commits the order for it.
"""

from datetime import date
from datetime import datetime
from datetime import time

from src.modules.catalogue.domain.errors import ProductionMachineNotFoundError
from src.modules.fulfillment.application.dto.production_order_dto import PlaceProductionOrderCommand
from src.modules.fulfillment.application.dto.production_order_dto import ProductionOrderResult
from src.modules.fulfillment.application.mappers.production_order_mapper import (
    ProductionOrderMapper,
)
from src.modules.fulfillment.application.services.commitments import Commitments
from src.modules.fulfillment.application.services.lifecycle_loader import AggregateIds
from src.modules.fulfillment.application.services.lifecycle_lock_plan import LockPlan
from src.modules.fulfillment.application.services.lot_release import release_by_planner
from src.modules.fulfillment.application.services.planned_window import window_calendar
from src.modules.fulfillment.application.services.queue_scope_locks import QueueScope
from src.modules.fulfillment.application.services.queue_scope_locks import assert_queue_scope_held
from src.modules.fulfillment.application.services.queue_scope_locks import lock_queue_scopes_first
from src.modules.fulfillment.application.services.queue_scope_locks import queue_scope_key
from src.modules.fulfillment.application.use_cases.production_schedule.recompute_machine_schedule import (
    RecomputeMachineSchedule,
)
from src.modules.fulfillment.domain.entities.lot_position import LotPosition
from src.modules.fulfillment.domain.entities.production_order import ProductionOrder
from src.modules.fulfillment.domain.errors import LotPositionNotFoundError
from src.modules.fulfillment.domain.errors import MachinePoolNotFoundError
from src.modules.fulfillment.domain.errors import ProductionOrderInvalidScheduleError
from src.modules.fulfillment.domain.errors import ProductionOrderNotFoundError
from src.modules.fulfillment.domain.services.commitment_rules import day_of
from src.modules.fulfillment.domain.services.production_order_rules import ProductionOrderRules
from src.modules.fulfillment.domain.services.production_order_rules import assert_capability_match
from src.modules.fulfillment.domain.services.production_order_rules import assert_machine_takes_work
from src.modules.fulfillment.domain.services.production_order_rules import (
    assert_pool_capability_match,
)
from src.modules.fulfillment.domain.services.production_order_rules import assert_pool_takes_work
from src.modules.fulfillment.domain.services.production_order_rules import position_is_manual
from src.modules.fulfillment.domain.services.scheduling import place
from src.modules.fulfillment.domain.value_objects.lifecycle_aggregate import LifecycleAggregate
from src.modules.fulfillment.domain.value_objects.plan_kind import PlanKind
from src.modules.fulfillment.domain.value_objects.production_status import ProductionOrderStatus
from src.modules.fulfillment.ports.outbound.fulfillment_settings_repository import (
    IFulfillmentSettingsRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.machine_calendar_repository import (
    IMachineCalendarRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.machine_pool_repository import (
    IMachinePoolRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_lot_repository import (
    IProductionLotRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_machine_repository import (
    IProductionMachineRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_order_repository import (
    IProductionOrderRepository,
)
from src.modules.platform.application.services.lookup import found_or_raise
from src.modules.platform.application.services.schedule_recompute_port import (
    recompute_schedule_after_commit,
)
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.services.edit_version import assert_edit_version
from src.modules.platform.domain.services.edit_version import bump_edit_version
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork
from src.shared_kernel.domain.services.changelog_service import append_changelog
from src.shared_kernel.domain.services.clock import now_utc


class PlaceProductionOrder:
    def __init__(
        self,
        order_repo: IProductionOrderRepository,
        lot_repo: IProductionLotRepository,
        machine_repo: IProductionMachineRepository,
        pool_repo: IMachinePoolRepository,
        calendar_repo: IMachineCalendarRepository,
        settings_repo: IFulfillmentSettingsRepository,
        *,
        uow: IUnitOfWork,
        lock_plan: LockPlan,
        commitments: Commitments,
        recompute_schedule: RecomputeMachineSchedule | None = None,
    ) -> None:
        self._orders = order_repo
        self._lots = lot_repo
        self._machines = machine_repo
        self._pools = pool_repo
        self._calendars = calendar_repo
        self._settings = settings_repo
        self._uow = uow
        self._lock_plan = lock_plan
        self._commitments = commitments
        self._recompute = recompute_schedule

    async def execute(
        self, actor: User, production_order_id: int, cmd: PlaceProductionOrderCommand
    ) -> ProductionOrderResult:
        ProductionOrderRules.assert_can_assign(actor)
        ProductionOrderRules.assert_can_manage(actor)
        ProductionOrderRules.assert_can_commit(actor)
        order = await self._load(production_order_id)
        _assert_placeable(actor, order)
        scopes = await lock_queue_scopes_first(
            self._orders,
            [(order.machine_id, order.machine_pool_id), _target_scope(order, cmd)],
        )
        await self._lock_plan.acquire(
            AggregateIds.of({LifecycleAggregate.PRODUCTION_ORDERS: [order.id]})
        )
        order = await self._load(production_order_id)
        _assert_placeable(actor, order)
        assert_queue_scope_held(scopes, order.machine_id, order.machine_pool_id, order.id)
        assert_edit_version(order, cmd.expected_edit_version, what=f"Production order #{order.id}")

        now = now_utc()
        moved_from = _lane(order)
        source = queue_scope_key(order.machine_id, order.machine_pool_id)
        await self._move(order, cmd, await self._position(order))
        if queue_scope_key(order.machine_id, order.machine_pool_id) != source:
            order.queue_sequence = await self._orders.next_queue_sequence(
                order.machine_id, order.machine_pool_id, preferred=cmd.queue_sequence
            )
        if cmd.day is None:
            order.pinned = False
            order.planned_start = None
            order.planned_end = None
            note = f"Given back to the scheduler on {_lane(order)} from {moved_from}, unpinned."
        else:
            await self._set_window(order, cmd.day, now)
            order.pinned = True
            order.planned_by_id = actor.id
            note = f"Placed on {_lane(order)} for {cmd.day} from {moved_from}, pinned."

        bump_edit_version(order)
        order.changed = now
        order.changes = append_changelog(order.changes, actor.full_name, note)
        saved = await self._orders.save(order)
        if cmd.day is None:
            await self._commitments.amend([saved], now)
        else:
            await self._commitments.record(PlanKind.AMENDMENT, [saved], {saved.id: cmd.day}, now)
            if not saved.lot_released:
                lot = await self._lots.get_by_id(saved.lot_id)
                if lot is not None:
                    await release_by_planner([lot], self._lots, actor, now)
                    saved.lot_released = True
        # A queue, a window and a pin feed no lifecycle status, so nothing is
        # reconciled.
        await self._uow.commit()
        log.info(f"Production order #{production_order_id} - {note}")

        await recompute_schedule_after_commit(
            self._recompute,
            after=(
                f"placing production order #{production_order_id}; the placement itself is "
                "committed."
            ),
        )
        return ProductionOrderMapper.to_result(saved)

    async def _load(self, production_order_id: int) -> ProductionOrder:
        return found_or_raise(
            await self._orders.get_by_id(production_order_id),
            ProductionOrderNotFoundError,
            f"Production order #{production_order_id} not found.",
        )

    async def _position(self, order: ProductionOrder) -> LotPosition:
        return found_or_raise(
            await self._lots.get_position_by_id(order.lot_position_id),
            LotPositionNotFoundError,
            f"Position #{order.lot_position_id} not found.",
        )

    async def _move(
        self, order: ProductionOrder, cmd: PlaceProductionOrderCommand, position: LotPosition
    ) -> None:
        """Puts the order on the target lane. A machine keeps the order's
        pool, as starting a pool order on a member does."""
        if cmd.machine_id is not None:
            machine = found_or_raise(
                await self._machines.get_by_id(cmd.machine_id),
                ProductionMachineNotFoundError,
                f"Machine #{cmd.machine_id} not found.",
            )
            assert_machine_takes_work(machine)
            assert_capability_match(machine, position.steps)
            order.machine_id = cmd.machine_id
        elif cmd.machine_pool_id is not None:
            pool = found_or_raise(
                await self._pools.get_by_id(cmd.machine_pool_id),
                MachinePoolNotFoundError,
                f"Machine pool #{cmd.machine_pool_id} not found.",
            )
            assert_pool_takes_work(pool, order)
            assert_pool_capability_match(pool, position.steps)
            order.machine_id = None
            order.machine_pool_id = cmd.machine_pool_id
        elif position_is_manual(position.steps):
            order.machine_id = None
            order.machine_pool_id = None
        else:
            raise ProductionOrderInvalidScheduleError(
                f"Production order #{order.id} needs a machine; only manual work is planned "
                "without one."
            )

    async def _set_window(self, order: ProductionOrder, day: date, now: datetime) -> None:
        """Lays the order's window from the first working moment of `day`
        on, refusing a day that has passed or has no working time left."""
        calendar = await window_calendar(order.machine_id, self._settings, self._calendars)
        if day < day_of(now, calendar.zone):
            raise ProductionOrderInvalidScheduleError(
                f"Production order #{order.id} cannot be placed on {day}, a day that has passed."
            )
        day_start = datetime.combine(day, time(), tzinfo=calendar.zone)
        start, end = place(max(day_start, now), order.estimated_duration_minutes, calendar)
        if day_of(start, calendar.zone) != day:
            raise ProductionOrderInvalidScheduleError(
                f"Production order #{order.id} cannot be placed on {day}: {_lane(order)} has "
                "no working time left on that day."
            )
        order.planned_start = start
        order.planned_end = end


def _assert_placeable(actor: User, order: ProductionOrder) -> None:
    ProductionOrderRules.assert_can_update(actor, order)
    if order.status != ProductionOrderStatus.QUEUED:
        raise ProductionOrderInvalidScheduleError(
            f"Production order #{order.id} is {order.status.value}; only a queued order can be "
            "placed on the planning board."
        )


def _lane(order: ProductionOrder) -> str:
    """The order's lane, as a changelog line names it."""
    if order.machine_id is not None:
        return f"machine #{order.machine_id}"
    if order.machine_pool_id is not None:
        return f"machine pool #{order.machine_pool_id}"
    return "the manual lane"


def _target_scope(order: ProductionOrder, cmd: PlaceProductionOrderCommand) -> QueueScope:
    """The queue the order joins, as _move resolves it."""
    if cmd.machine_id is not None:
        return (cmd.machine_id, order.machine_pool_id)
    return (None, cmd.machine_pool_id)
