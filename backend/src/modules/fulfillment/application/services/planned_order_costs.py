"""
What open production orders are expected to cost: their planned time at the
rates in force today. Nothing of it is stored, and the real cost takes its
place once an order is completed. It checks no permission, so a use case
that returns its result does.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from src.modules.fulfillment.domain.entities.cost_rate import CostRate
from src.modules.fulfillment.domain.entities.lot_step import LotStep
from src.modules.fulfillment.domain.entities.machine_planning import MachinePlanning
from src.modules.fulfillment.domain.entities.production_order import ProductionOrder
from src.modules.fulfillment.domain.entities.production_order_cost import CostParts
from src.modules.fulfillment.domain.entities.production_order_cost import CostTerms
from src.modules.fulfillment.domain.entities.production_order_cost import WorkMinutes
from src.modules.fulfillment.domain.services.cost_rate_rules import RateKey
from src.modules.fulfillment.domain.services.cost_rate_rules import rates_on
from src.modules.fulfillment.domain.services.expected_setup import planning_duration_minutes
from src.modules.fulfillment.domain.services.production_order_cost_rules import build_terms
from src.modules.fulfillment.domain.services.production_order_cost_rules import cost_parts
from src.modules.fulfillment.domain.services.production_order_cost_rules import planned_minutes
from src.modules.fulfillment.domain.services.production_order_cost_rules import (
    planned_unattended_share,
)
from src.modules.fulfillment.domain.value_objects.cost_gap import CostGap
from src.modules.fulfillment.domain.value_objects.cost_rate_kind import CostRateKind
from src.modules.fulfillment.ports.outbound.fulfillment_settings_repository import (
    IFulfillmentSettingsRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.cost_rate_repository import (
    ICostRateRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.person_planning_repository import (
    IPersonPlanningRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_lot_repository import (
    IProductionLotRepository,
)
from src.modules.platform.application.services.tenant_timezone import tenant_zone
from src.shared_kernel.domain.services.clock import now_utc


@dataclass(frozen=True, kw_only=True)
class PlannedOrderCost:
    terms: CostTerms
    minutes: WorkMinutes
    parts: CostParts


class PlannedOrderCosts:
    def __init__(
        self,
        rates: ICostRateRepository,
        planning: IPersonPlanningRepository,
        lots: IProductionLotRepository,
        settings: IFulfillmentSettingsRepository,
    ) -> None:
        self._rates = rates
        self._planning = planning
        self._lots = lots
        self._settings = settings

    async def read(
        self, orders: Sequence[ProductionOrder]
    ) -> dict[int, PlannedOrderCost | list[CostGap]]:
        """The expected cost of each order by its id, or what is missing to
        know it."""
        if not orders:
            return {}
        today = now_utc().astimezone(await tenant_zone(self._settings)).date()
        rates = rates_on(await self._rates.get_started_by(today), today)
        machines = {
            p.machine_id: p
            for p in await self._planning.get_machines_by_machine_ids(
                sorted({o.machine_id for o in orders if o.machine_id is not None})
            )
        }
        steps = {
            p.id: p.steps
            for p in await self._lots.get_positions_by_ids(
                sorted({o.lot_position_id for o in orders})
            )
        }
        return {
            o.id: _planned(o, steps.get(o.lot_position_id, []), rates, machines) for o in orders
        }


def missing_rates(machine_id: int | None, rates: dict[RateKey, CostRate]) -> list[CostGap]:
    """The rates of one day that work on the machine, or without one, lacks."""
    gaps: list[CostGap] = []
    if machine_id is not None and (CostRateKind.MACHINE, machine_id) not in rates:
        gaps.append(CostGap.MACHINE_RATE)
    if (CostRateKind.PRODUCTION_LABOUR, None) not in rates:
        gaps.append(CostGap.LABOUR_RATE)
    return gaps


def _planned(
    order: ProductionOrder,
    steps: Sequence[LotStep],
    rates: dict[RateKey, CostRate],
    machines: dict[int, MachinePlanning],
) -> PlannedOrderCost | list[CostGap]:
    duration = planning_duration_minutes(order, steps)
    gaps = missing_rates(order.machine_id, rates)
    if order.machine_id is None and order.machine_pool_id is not None:
        gaps.append(CostGap.MACHINE)
    if duration <= 0:
        gaps.append(CostGap.TIME)
    if gaps:
        return gaps
    machine = (
        machines.get(order.machine_id, MachinePlanning.default_for(order.machine_id))
        if order.machine_id is not None
        else None
    )
    setup = (
        order.expected_setup_minutes
        if order.expected_setup_minutes is not None
        else sum(s.estimated_setup_minutes or 0 for s in steps)
    )
    share = planned_unattended_share(steps, machine.default_unattended_share) if machine else 0.0
    minutes = planned_minutes(duration, setup, share)
    terms = build_terms(
        rates.get((CostRateKind.MACHINE, order.machine_id)),
        rates[(CostRateKind.PRODUCTION_LABOUR, None)],
        machine,
        steps,
    )
    return PlannedOrderCost(terms=terms, minutes=minutes, parts=cost_parts(minutes, terms))
