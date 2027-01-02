"""
Keeps the frozen costs of the completed production orders in step with their
learning samples, which hold the actual minutes. It runs as a job right after
the sample sync and is idempotent: a cost is written once per sample, and
when the sample was superseded its cost is superseded too.

An order whose completion day no rate covers stays without a cost until one
does, so a rate entered later with an earlier start fills it in. A cost that
replaces another one of the same completion keeps the terms of the row it
replaces, since a late assessment changes the minutes and not the prices.
"""

from datetime import date
from datetime import datetime

from src.modules.fulfillment.domain.entities.cost_rate import CostRate
from src.modules.fulfillment.domain.entities.lot_step import LotStep
from src.modules.fulfillment.domain.entities.machine_planning import MachinePlanning
from src.modules.fulfillment.domain.entities.production_order_cost import CostTerms
from src.modules.fulfillment.domain.services.cost_rate_rules import RateKey
from src.modules.fulfillment.domain.services.cost_rate_rules import rates_on
from src.modules.fulfillment.domain.services.production_order_cost_rules import FULL_TENDING_LOAD
from src.modules.fulfillment.domain.services.production_order_cost_rules import build_cost
from src.modules.fulfillment.domain.services.production_order_cost_rules import persons_for
from src.modules.fulfillment.domain.services.production_order_cost_rules import (
    planned_unattended_share,
)
from src.modules.fulfillment.domain.value_objects.cost_rate_kind import CostRateKind
from src.modules.fulfillment.ports.outbound.fulfillment_settings_repository import (
    IFulfillmentSettingsRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.cost_rate_repository import (
    ICostRateRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.learned_estimate_sample_repository import (
    ILearnedEstimateSampleRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.person_planning_repository import (
    IPersonPlanningRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_lot_repository import (
    IProductionLotRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_order_cost_repository import (
    IProductionOrderCostRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_order_cost_repository import (
    UncostedOrder,
)
from src.modules.fulfillment.ports.outbound.repositories.production_order_repository import (
    IProductionOrderRepository,
)
from src.modules.platform.application.services.tenant_timezone import tenant_zone
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork
from src.shared_kernel.domain.services.clock import as_utc
from src.shared_kernel.domain.services.clock import now_utc

# Orders costed per pass; a backlog drains over the next passes.
BATCH_SIZE = 200

type _Rates = tuple[CostRate | None, CostRate]


class SyncProductionOrderCosts:
    def __init__(
        self,
        costs: IProductionOrderCostRepository,
        samples: ILearnedEstimateSampleRepository,
        rates: ICostRateRepository,
        orders: IProductionOrderRepository,
        lots: IProductionLotRepository,
        planning: IPersonPlanningRepository,
        settings: IFulfillmentSettingsRepository,
        *,
        uow: IUnitOfWork,
    ) -> None:
        self._costs = costs
        self._samples = samples
        self._rates = rates
        self._orders = orders
        self._lots = lots
        self._planning = planning
        self._settings = settings
        self._uow = uow

    async def execute(self, now: datetime | None = None) -> int:
        """Supersedes the costs that no longer hold and writes the next batch
        of missing ones; returns how many it wrote."""
        moment = as_utc(now or now_utc())
        superseded = await self._costs.supersede_outdated(moment)
        waiting = await self._costs.get_uncosted()
        kept = await self._kept_terms(waiting)
        rates = await self._rates_by_order(waiting)
        # Chosen before the batch is cut, so orders waiting for a rate never
        # fill it and hold the others back.
        batch = [o for o in waiting if o.order_id in kept or o.order_id in rates][:BATCH_SIZE]
        if batch:
            await self._write(batch, kept, rates, moment)
        if superseded or batch:
            await self._uow.commit()
        if batch:
            log.info(f"Costed {len(batch)} completed production order(s).")
        return len(batch)

    async def _kept_terms(self, waiting: list[UncostedOrder]) -> dict[int, CostTerms]:
        """The terms of the cost each order had before, unless the order was
        completed anew since."""
        previous = await self._costs.get_awaiting_replacement()
        return {
            o.order_id: previous[o.order_id].terms
            for o in waiting
            if o.order_id in previous and previous[o.order_id].completed_at == o.completed_at
        }

    async def _rates_by_order(self, waiting: list[UncostedOrder]) -> dict[int, _Rates]:
        """The machine and labour rate in force on each order's completion
        day, for the orders that have all the rates they need."""
        if not waiting:
            return {}
        zone = await tenant_zone(self._settings)
        days = {o.order_id: o.completed_at.astimezone(zone).date() for o in waiting}
        history = await self._rates.get_started_by(max(days.values()))
        by_day: dict[date, dict[RateKey, CostRate]] = {
            day: rates_on(history, day) for day in set(days.values())
        }
        found: dict[int, _Rates] = {}
        for order in waiting:
            on_day = by_day[days[order.order_id]]
            labour = on_day.get((CostRateKind.PRODUCTION_LABOUR, None))
            machine = on_day.get((CostRateKind.MACHINE, order.machine_id))
            if labour is not None and (machine is not None or order.machine_id is None):
                found[order.order_id] = (machine, labour)
        return found

    async def _write(
        self,
        batch: list[UncostedOrder],
        kept: dict[int, CostTerms],
        rates: dict[int, _Rates],
        moment: datetime,
    ) -> None:
        ids = [o.order_id for o in batch]
        samples = {
            s.production_order_id: s for s in await self._samples.get_active_by_order_ids(ids)
        }
        steps = await self._steps(ids)
        planning = {
            p.machine_id: p
            for p in await self._planning.get_machines_by_machine_ids(
                sorted({o.machine_id for o in batch if o.machine_id is not None})
            )
        }
        for order in batch:
            machine = (
                planning.get(order.machine_id, MachinePlanning.default_for(order.machine_id))
                if order.machine_id is not None
                else None
            )
            own_steps = steps.get(order.order_id, [])
            terms = kept.get(order.order_id) or _terms(rates[order.order_id], machine, own_steps)
            share = (
                planned_unattended_share(own_steps, machine.default_unattended_share)
                if machine
                else 0.0
            )
            await self._costs.add(
                build_cost(samples[order.order_id], order.machine_id, terms, share, moment)
            )

    async def _steps(self, order_ids: list[int]) -> dict[int, list[LotStep]]:
        orders = await self._orders.get_by_ids(order_ids)
        positions = {
            p.id: p.steps
            for p in await self._lots.get_positions_by_ids(
                sorted({o.lot_position_id for o in orders})
            )
        }
        return {o.id: positions.get(o.lot_position_id, []) for o in orders}


def _terms(rates: _Rates, machine: MachinePlanning | None, steps: list[LotStep]) -> CostTerms:
    machine_rate, labour_rate = rates
    return CostTerms(
        machine_rate_id=machine_rate.id if machine_rate else None,
        machine_hourly=machine_rate.amount if machine_rate else 0,
        labour_rate_id=labour_rate.id,
        labour_hourly=labour_rate.amount,
        tending_load=machine.tending_load if machine else FULL_TENDING_LOAD,
        persons=persons_for(steps),
    )
