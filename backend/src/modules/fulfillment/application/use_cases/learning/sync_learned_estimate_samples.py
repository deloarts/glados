"""
Keeps the learning samples in step with the completed production orders. It
runs as a job every few minutes, so it also takes in orders completed before
learning existed, and it is idempotent: an order gets a sample once, a
reversal of its final completion supersedes that sample, and an assessment
recorded after the sample supersedes it as well, so the next pass writes the
sample again from the assessment.
"""

from collections.abc import Iterable
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from datetime import datetime
from datetime import timedelta
from datetime import tzinfo

from src.modules.catalogue.ports.outbound.catalogue_queries import IMadeItemQueries
from src.modules.fulfillment.application.services.scheduling_context import build_machine_calendars
from src.modules.fulfillment.application.services.scheduling_context import holiday_dates
from src.modules.fulfillment.domain.entities.production_order import ProductionOrder
from src.modules.fulfillment.domain.policies.booked_work import Window
from src.modules.fulfillment.domain.policies.booked_work import WorkSpan
from src.modules.fulfillment.domain.policies.booked_work import derive_work_spans
from src.modules.fulfillment.domain.services.learning_samples import ProcessEstimate
from src.modules.fulfillment.domain.services.learning_samples import SampleInput
from src.modules.fulfillment.domain.services.learning_samples import booked_order
from src.modules.fulfillment.domain.services.learning_samples import build_sample
from src.modules.fulfillment.domain.services.learning_samples import merge_windows
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import MachineCalendar
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import (
    build_machine_calendar,
)
from src.modules.fulfillment.ports.outbound.fulfillment_settings_repository import (
    IFulfillmentSettingsRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.crew_repository import IShiftRepository
from src.modules.fulfillment.ports.outbound.repositories.learned_estimate_sample_repository import (
    ILearnedEstimateSampleRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.machine_calendar_repository import (
    IMachineCalendarRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.person_planning_repository import (
    IPersonPlanningRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_lot_repository import (
    IProductionLotRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_order_repository import (
    IProductionOrderRepository,
)
from src.modules.platform.application.services.tenant_timezone import tenant_zone
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork
from src.shared_kernel.domain.services.clock import as_utc
from src.shared_kernel.domain.services.clock import now_utc

# Orders sampled per pass; a backlog drains over the next passes.
BATCH_SIZE = 200


@dataclass(frozen=True)
class _Calendars:
    zone: tzinfo
    default: MachineCalendar
    machines: dict[int, MachineCalendar]
    unattended: dict[int, MachineCalendar]
    operators: dict[int, MachineCalendar]


def _windows(calendars: Iterable[MachineCalendar], first: date, last: date) -> list[Window]:
    windows: list[Window] = []
    for calendar in calendars:
        for offset in range((last - first).days + 1):
            windows.extend(calendar.windows_on(first + timedelta(days=offset)))
    return merge_windows(windows)


class SyncLearnedEstimateSamples:
    def __init__(
        self,
        samples: ILearnedEstimateSampleRepository,
        orders: IProductionOrderRepository,
        lots: IProductionLotRepository,
        made_items: IMadeItemQueries,
        calendars: IMachineCalendarRepository,
        settings: IFulfillmentSettingsRepository,
        planning: IPersonPlanningRepository,
        shifts: IShiftRepository,
        *,
        uow: IUnitOfWork,
    ) -> None:
        self._samples = samples
        self._orders = orders
        self._lots = lots
        self._made_items = made_items
        self._calendars = calendars
        self._settings = settings
        self._planning = planning
        self._shifts = shifts
        self._uow = uow

    async def execute(self, now: datetime | None = None) -> int:
        """Supersedes what no longer holds and samples the next batch of
        completed orders; returns how many samples it wrote."""
        moment = as_utc(now or now_utc())
        stale_order_ids = await self._samples.get_order_ids_with_newer_assessment()
        stale = [s.id for s in await self._samples.get_active_by_order_ids(stale_order_ids)]
        superseded = [*await self._samples.get_sample_ids_of_reopened_orders(), *stale]
        await self._samples.mark_superseded(superseded, moment)
        order_ids = await self._samples.get_completed_order_ids_without_sample(BATCH_SIZE)
        orders = await self._orders.get_by_ids(order_ids) if order_ids else []
        if orders:
            await self._write(orders, moment)
        if superseded or orders:
            await self._uow.commit()
        if orders:
            log.info(f"Learning sampled {len(orders)} completed production order(s).")
        return len(orders)

    async def _write(self, orders: Sequence[ProductionOrder], moment: datetime) -> None:
        positions = {
            p.id: p
            for p in await self._lots.get_positions_by_ids(
                sorted({o.lot_position_id for o in orders})
            )
        }
        processes = await self._processes(orders)
        others = await self._other_manual_spans(orders, moment)
        calendars = await self._load_calendars(orders, others)
        for order in orders:
            position = positions.get(order.lot_position_id)
            completed_at = as_utc(order.actual_end or moment)
            await self._samples.add(
                build_sample(
                    SampleInput(
                        order=order,
                        steps=position.steps if position else [],
                        processes=processes,
                        expected_complexity=position.expected_complexity if position else None,
                        windows=self._order_windows(order, calendars, completed_at),
                        operator_windows=self._operator_windows(order, calendars, completed_at),
                        other_manual_spans=[
                            span
                            for oid, spans in others.items()
                            if oid != order.id
                            for span in spans
                        ]
                        if order.machine_id is None
                        else [],
                        completed_at=completed_at,
                        now=moment,
                    )
                )
            )

    async def _processes(self, orders: Sequence[ProductionOrder]) -> dict[int, ProcessEstimate]:
        found: dict[int, ProcessEstimate] = {}
        for made_item_id in sorted({o.made_item_id for o in orders if o.made_item_id}):
            item = await self._made_items.get_by_id(made_item_id)
            for process in item.processes if item else []:
                found[process.id] = ProcessEstimate(
                    setup_minutes=process.estimated_setup_minutes,
                    minutes_per_piece=process.estimated_minutes_per_piece,
                )
        return found

    async def _other_manual_spans(
        self, orders: Sequence[ProductionOrder], moment: datetime
    ) -> dict[int, list[WorkSpan]]:
        """The booked spans of every manual order that ran alongside the
        batch's manual orders, keyed by order id."""
        manual = [o for o in orders if o.machine_id is None and o.actual_start is not None]
        if not manual:
            return {}
        start = min(as_utc(o.actual_start) for o in manual if o.actual_start is not None)
        end = max(as_utc(o.actual_end or moment) for o in manual)
        ids = await self._samples.get_manual_order_ids_worked_between(start, end)
        loaded = {o.id: o for o in orders}
        missing = [i for i in ids if i not in loaded]
        for other in await self._orders.get_by_ids(missing) if missing else []:
            loaded[other.id] = other
        return {
            oid: derive_work_spans(booked_order(o), as_utc(o.actual_end or moment))
            for oid, o in loaded.items()
            if oid in ids
        }

    async def _load_calendars(
        self, orders: Sequence[ProductionOrder], others: dict[int, list[WorkSpan]]
    ) -> _Calendars:
        zone = await tenant_zone(self._settings)
        production = await self._settings.get_production()
        holidays = await holiday_dates(self._calendars)
        machine_ids = sorted({o.machine_id for o in orders if o.machine_id is not None})
        machines = await build_machine_calendars(
            machine_ids,
            self._calendars,
            production.default_weekly_hours,
            zone=zone,
            holidays=holidays,
        )
        unattended = {
            m.machine_id: build_machine_calendar(m.unattended_weekly_hours, None, {}, zone=zone)
            for m in await self._planning.get_machines_by_machine_ids(machine_ids)
        }
        operator_ids = sorted(
            {s.operator_id for spans in others.values() for s in spans if s.operator_id}
        )
        people = await self._planning.get_people_by_user_ids(operator_ids)
        shift_ids = sorted({p.default_shift_id for p in people if p.default_shift_id})
        shifts = {s.id: s for s in await self._shifts.get_by_ids(shift_ids)}
        operators = {
            p.user_id: build_machine_calendar(
                shifts[p.default_shift_id].weekly_hours, None, {}, zone=zone, holidays=holidays
            )
            for p in people
            if p.default_shift_id in shifts
        }
        return _Calendars(
            zone=zone,
            default=build_machine_calendar(
                production.default_weekly_hours, None, {}, zone=zone, holidays=holidays
            ),
            machines=machines,
            unattended=unattended,
            operators=operators,
        )

    @staticmethod
    def _days(order: ProductionOrder, calendars: _Calendars, end: datetime) -> tuple[date, date]:
        start = as_utc(order.actual_start or end)
        return (
            start.astimezone(calendars.zone).date() - timedelta(days=1),
            end.astimezone(calendars.zone).date() + timedelta(days=1),
        )

    def _order_windows(
        self, order: ProductionOrder, calendars: _Calendars, end: datetime
    ) -> list[Window]:
        first, last = self._days(order, calendars, end)
        if order.machine_id is None:
            return _windows([calendars.default], first, last)
        own = [calendars.machines.get(order.machine_id, calendars.default)]
        if order.machine_id in calendars.unattended:
            own.append(calendars.unattended[order.machine_id])
        return _windows(own, first, last)

    def _operator_windows(
        self, order: ProductionOrder, calendars: _Calendars, end: datetime
    ) -> dict[int, list[Window]]:
        if order.machine_id is not None:
            return {}
        first, last = self._days(order, calendars, end)
        return {
            user_id: _windows([calendar], first, last)
            for user_id, calendar in calendars.operators.items()
        }
