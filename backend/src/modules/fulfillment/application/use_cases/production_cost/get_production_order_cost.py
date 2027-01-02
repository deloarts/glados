"""
Reads what one production order cost, or what it is expected to cost at
today's rates while it is open. Needs read:costs.
"""

from src.modules.fulfillment.application.dto.production_cost_dto import OrderCostPartResult
from src.modules.fulfillment.application.dto.production_cost_dto import OrderCostResult
from src.modules.fulfillment.application.dto.production_cost_dto import ProductionOrderCostResult
from src.modules.fulfillment.application.services.planned_order_costs import PlannedOrderCosts
from src.modules.fulfillment.application.services.planned_order_costs import missing_rates
from src.modules.fulfillment.domain.entities.production_order import ProductionOrder
from src.modules.fulfillment.domain.entities.production_order_cost import CostParts
from src.modules.fulfillment.domain.entities.production_order_cost import CostTerms
from src.modules.fulfillment.domain.entities.production_order_cost import WorkMinutes
from src.modules.fulfillment.domain.errors import ProductionOrderNotFoundError
from src.modules.fulfillment.domain.services.cost_rate_rules import rates_on
from src.modules.fulfillment.domain.value_objects.cost_gap import CostGap
from src.modules.fulfillment.domain.value_objects.production_status import ProductionOrderStatus
from src.modules.fulfillment.ports.outbound.fulfillment_settings_repository import (
    IFulfillmentSettingsRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.cost_rate_repository import (
    ICostRateRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.learned_estimate_sample_repository import (
    ILearnedEstimateSampleRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_order_cost_repository import (
    IProductionOrderCostRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_order_repository import (
    IProductionOrderRepository,
)
from src.modules.platform.application.services.lookup import found_or_raise
from src.modules.platform.application.services.tenant_timezone import tenant_zone
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.services.cost_permission_rules import assert_can_read_costs


class GetProductionOrderCost:
    def __init__(
        self,
        orders: IProductionOrderRepository,
        costs: IProductionOrderCostRepository,
        samples: ILearnedEstimateSampleRepository,
        rates: ICostRateRepository,
        planned: PlannedOrderCosts,
        settings: IFulfillmentSettingsRepository,
    ) -> None:
        self._orders = orders
        self._costs = costs
        self._samples = samples
        self._rates = rates
        self._planned = planned
        self._settings = settings

    async def execute(self, actor: User, order_id: int) -> ProductionOrderCostResult:
        assert_can_read_costs(actor)
        order = found_or_raise(
            await self._orders.get_by_id(order_id),
            ProductionOrderNotFoundError,
            f"Production order #{order_id} not found.",
        )
        cost: OrderCostResult | None = None
        gaps: list[CostGap] = []
        if order.status == ProductionOrderStatus.COMPLETED:
            found = await self._costs.get_active_by_order_ids([order.id])
            if found:
                cost = await self._result(found[0].terms, found[0].minutes, found[0].parts, True)
            else:
                gaps = await self._why_uncosted(order)
        elif order.status != ProductionOrderStatus.CANCELED:
            planned = (await self._planned.read([order]))[order.id]
            if isinstance(planned, list):
                gaps = planned
            else:
                cost = await self._result(planned.terms, planned.minutes, planned.parts, False)
        return ProductionOrderCostResult(production_order_id=order.id, cost=cost, gaps=gaps)

    async def _why_uncosted(self, order: ProductionOrder) -> list[CostGap]:
        samples = await self._samples.get_active_by_order_ids([order.id])
        if not samples:
            return []
        if samples[0].actual_total_minutes <= 0:
            return [CostGap.TIME]
        zone = await tenant_zone(self._settings)
        day = samples[0].completed_at.astimezone(zone).date()
        return missing_rates(order.machine_id, rates_on(await self._rates.get_started_by(day), day))

    async def _result(
        self, terms: CostTerms, minutes: WorkMinutes, parts: CostParts, is_actual: bool
    ) -> OrderCostResult:
        machine_rate = (
            await self._rates.get_by_id(terms.machine_rate_id)
            if terms.machine_rate_id is not None
            else None
        )
        labour_rate = await self._rates.get_by_id(terms.labour_rate_id)
        return OrderCostResult(
            is_actual=is_actual,
            split_estimated=minutes.split_estimated,
            setup=OrderCostPartResult(
                minutes=minutes.setup, machine=parts.machine_setup, labour=parts.labour_setup
            ),
            attended=OrderCostPartResult(
                minutes=minutes.attended,
                machine=parts.machine_attended,
                labour=parts.labour_attended,
            ),
            unattended=OrderCostPartResult(
                minutes=minutes.unattended, machine=parts.machine_unattended, labour=0
            ),
            machine=parts.machine,
            labour=parts.labour,
            total=parts.total,
            machine_hourly=terms.machine_hourly if terms.machine_rate_id is not None else None,
            machine_rate_from=machine_rate.valid_from if machine_rate else None,
            labour_hourly=terms.labour_hourly,
            labour_rate_from=labour_rate.valid_from if labour_rate else None,
            persons=terms.persons,
            tending_load=terms.tending_load,
        )
