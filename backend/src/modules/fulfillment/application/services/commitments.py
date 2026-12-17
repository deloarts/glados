"""
Records commitments (domain/services/commitment_rules.py). Committing writes
a plan of kind committed or amendment with one entry per order, the machine
or pool, the queue place and the forecast the order had, and points each
order at that plan with the day it was committed for. Uncommitting clears
both. Committing a lot's promise copies its forecast finish. The caller
holds the transaction and commits it.
"""

from collections.abc import Mapping
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from datetime import datetime
from datetime import timedelta
from datetime import tzinfo

from src.modules.fulfillment.application.services.scheduling_context import holiday_dates
from src.modules.fulfillment.domain.entities.admin_settings.planning import AdminPlanningSettings
from src.modules.fulfillment.domain.entities.production_order import ProductionOrder
from src.modules.fulfillment.domain.entities.production_plan import ProductionPlan
from src.modules.fulfillment.domain.entities.production_plan import ProductionPlanEntry
from src.modules.fulfillment.domain.services.commitment_rules import day_of
from src.modules.fulfillment.domain.services.plan_baseline import commit_horizon_end
from src.modules.fulfillment.domain.services.scheduling.engine import CONSTRUCTIVE_ENGINE
from src.modules.fulfillment.domain.services.scheduling.engine import CONSTRUCTIVE_ENGINE_VERSION
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import MachineCalendar
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import (
    build_machine_calendar,
)
from src.modules.fulfillment.domain.value_objects.plan_kind import PlanKind
from src.modules.fulfillment.domain.value_objects.plan_kind import PlanStatus
from src.modules.fulfillment.ports.outbound.fulfillment_settings_repository import (
    IFulfillmentSettingsRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.machine_calendar_repository import (
    IMachineCalendarRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_order_repository import (
    IProductionOrderRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_plan_repository import (
    IProductionPlanRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.promise_status_repository import (
    IPromiseStatusRepository,
)
from src.modules.platform.application.services.tenant_timezone import tenant_zone
from src.shared_kernel.domain.services.clock import as_utc


@dataclass(frozen=True)
class CommitHorizon:
    """The committed horizon as of `now`: the tenant's zone and day, the
    shop's default calendar the working days are counted on, the planning
    settings, and the moment the horizon ends."""

    now: datetime
    zone: tzinfo
    today: date
    calendar: MachineCalendar
    planning: AdminPlanningSettings
    end: datetime

    @property
    def last_day(self) -> date:
        """The last tenant day inside the horizon."""
        return day_of(self.end, self.zone) - timedelta(days=1)


async def commit_horizon(
    settings: IFulfillmentSettingsRepository,
    calendars: IMachineCalendarRepository,
    now: datetime,
) -> CommitHorizon:
    """The horizon counted in working days of the default calendar, as the
    nightly baseline counts it."""
    zone = await tenant_zone(settings)
    today = day_of(now, zone)
    planning = await settings.get_planning()
    production = await settings.get_production()
    calendar = build_machine_calendar(
        production.default_weekly_hours,
        None,
        {},
        zone=zone,
        holidays=await holiday_dates(calendars),
    )
    end = commit_horizon_end(today, planning.commit_horizon_working_days, calendar)
    return CommitHorizon(now, zone, today, calendar, planning, end)


def _entry(order: ProductionOrder) -> ProductionPlanEntry:
    return ProductionPlanEntry(
        id=0,
        production_order_id=order.id,
        lot_position_id=order.lot_position_id,
        lot_id=order.lot_id,
        position_sequence=order.lot_position_sequence,
        production_order_number=order.production_order_number,
        machine_id=order.machine_id,
        machine_pool_id=order.machine_pool_id,
        queue_sequence=order.queue_sequence,
        planned_start=order.planned_start,
        planned_end=order.planned_end,
        duration_minutes=order.estimated_duration_minutes,
    )


class Commitments:
    def __init__(
        self,
        plan_repo: IProductionPlanRepository,
        order_repo: IProductionOrderRepository,
        promise_repo: IPromiseStatusRepository,
        settings_repo: IFulfillmentSettingsRepository,
    ) -> None:
        self._plans = plan_repo
        self._orders = order_repo
        self._promises = promise_repo
        self._settings = settings_repo

    async def record(
        self,
        kind: PlanKind,
        orders: Sequence[ProductionOrder],
        days: Mapping[int, date],
        now: datetime,
    ) -> int | None:
        """Commits each order for its day in `days`, else its committed day,
        else its forecast day, under one new plan of `kind`, and returns the
        plan's id; None when no order has a day. The orders are updated in
        place."""
        zone = await tenant_zone(self._settings)
        dated = [(order, day) for order in orders if (day := _day(order, days, zone)) is not None]
        if not dated:
            return None
        plan = await self._plans.add(
            ProductionPlan(
                id=0,
                kind=kind,
                engine=CONSTRUCTIVE_ENGINE,
                engine_version=CONSTRUCTIVE_ENGINE_VERSION,
                plan_day=day_of(now, zone),
                created=as_utc(now),
                status=PlanStatus.RECORDED,
                entries=[_entry(order) for order, _ in dated],
            )
        )
        for order, day in dated:
            order.committed_plan_id = plan.id
            order.committed_day = day
        await self._orders.save_commitments([order for order, _ in dated])
        return plan.id

    async def amend(
        self, orders: Sequence[ProductionOrder], now: datetime, *, redate: bool = False
    ) -> None:
        """Records a manual edit of committed orders as an amendment; a
        provisional order stays provisional. With `redate` each order is
        committed for its new forecast day, as for a window a planner set,
        else it keeps its committed day."""
        committed = [order for order in orders if order.committed_plan_id is not None]
        zone = await tenant_zone(self._settings)
        days = (
            {o.id: day_of(o.planned_start, zone) for o in committed if o.planned_start is not None}
            if redate
            else {}
        )
        await self.record(PlanKind.AMENDMENT, committed, days, now)

    async def commit_promises(
        self, plan_id: int, lot_ids: list[int] | None, *, overwrite: bool
    ) -> int:
        """Commits the forecast finish of the lots' promises, every open lot's
        for `lot_ids` None; see IPromiseStatusRepository.mark_lot_promises_committed."""
        return await self._promises.mark_lot_promises_committed(
            plan_id, lot_ids, overwrite=overwrite
        )

    async def uncommit(self, orders: Sequence[ProductionOrder]) -> None:
        for order in orders:
            order.committed_plan_id = None
            order.committed_day = None
        await self._orders.save_commitments(list(orders))


def _day(order: ProductionOrder, days: Mapping[int, date], zone: tzinfo) -> date | None:
    if order.id in days:
        return days[order.id]
    if order.committed_day is not None:
        return order.committed_day
    return day_of(order.planned_start, zone) if order.planned_start is not None else None
