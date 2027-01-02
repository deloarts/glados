"""
Reads what the completed production orders of a period cost per machine and
month. A month is one of the tenant's timezone. Needs read:costs.
"""

from collections import defaultdict
from datetime import date

from src.modules.fulfillment.application.dto.production_cost_dto import MachineCostResult
from src.modules.fulfillment.application.dto.production_cost_dto import MachineCostsResult
from src.modules.fulfillment.application.dto.production_cost_dto import MachineMonthCostResult
from src.modules.fulfillment.ports.outbound.fulfillment_settings_repository import (
    IFulfillmentSettingsRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_machine_repository import (
    IProductionMachineRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_order_cost_repository import (
    CostScope,
)
from src.modules.fulfillment.ports.outbound.repositories.production_order_cost_repository import (
    IProductionOrderCostRepository,
)
from src.modules.platform.application.services.tenant_timezone import tenant_zone
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.services.cost_permission_rules import assert_can_read_costs


class GetMachineCosts:
    def __init__(
        self,
        costs: IProductionOrderCostRepository,
        machines: IProductionMachineRepository,
        settings: IFulfillmentSettingsRepository,
    ) -> None:
        self._costs = costs
        self._machines = machines
        self._settings = settings

    async def execute(self, actor: User, scope: CostScope) -> MachineCostsResult:
        assert_can_read_costs(actor)
        zone = await tenant_zone(self._settings)
        sums: dict[int | None, dict[date, tuple[int, int]]] = defaultdict(dict)
        for row in await self._costs.get_completed_between(scope, zone):
            month = row.completed_at.astimezone(zone).date().replace(day=1)
            machine, labour = sums[row.machine_id].get(month, (0, 0))
            sums[row.machine_id][month] = (machine + row.machine, labour + row.labour)
        names = {
            m.id: m.internal_name
            for m in await self._machines.get_by_ids(sorted(i for i in sums if i is not None))
        }
        rows = [_row(i, names.get(i) if i is not None else None, m) for i, m in sums.items()]
        return MachineCostsResult(
            months=_months(scope.date_from, scope.date_to),
            rows=sorted(rows, key=lambda r: (-r.total, r.machine_name or "")),
            uncosted_orders=await self._costs.count_uncosted_between(scope, zone),
        )


def _row(
    machine_id: int | None, name: str | None, months: dict[date, tuple[int, int]]
) -> MachineCostResult:
    machine = sum(m for m, _ in months.values())
    labour = sum(la for _, la in months.values())
    return MachineCostResult(
        machine_id=machine_id,
        machine_name=name,
        months=[
            MachineMonthCostResult(month=month, machine=m, labour=la, total=m + la)
            for month, (m, la) in sorted(months.items())
        ],
        machine=machine,
        labour=labour,
        total=machine + labour,
    )


def _months(first: date, last: date) -> list[date]:
    found = [first.replace(day=1)]
    while (found[-1].year, found[-1].month) < (last.year, last.month):
        at = found[-1]
        found.append(date(at.year + at.month // 12, at.month % 12 + 1, 1))
    return found
