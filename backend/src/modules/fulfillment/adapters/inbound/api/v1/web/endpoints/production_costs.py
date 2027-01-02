"""
What finished and running production cost. Needs read:costs, checked in the
use cases.
"""

from fastapi import Depends
from fastapi import Query
from fastapi.routing import APIRouter

from src.modules.fulfillment.adapters.inbound.api.deps.production_costs import (
    get_expected_made_item_cost_use_case,
)
from src.modules.fulfillment.adapters.inbound.api.deps.production_costs import get_lot_cost_use_case
from src.modules.fulfillment.adapters.inbound.api.deps.production_costs import (
    get_machine_costs_use_case,
)
from src.modules.fulfillment.adapters.inbound.api.deps.production_costs import (
    get_made_item_cost_use_case,
)
from src.modules.fulfillment.adapters.inbound.api.deps.production_costs import (
    get_production_order_cost_use_case,
)
from src.modules.fulfillment.adapters.inbound.api.deps.production_costs import (
    get_project_cost_use_case,
)
from src.modules.fulfillment.adapters.inbound.api.schemas.production_cost_schema import (
    MachineCostFilterParams,
)
from src.modules.fulfillment.application.dto.production_cost_dto import ExpectedMadeItemCostResult
from src.modules.fulfillment.application.dto.production_cost_dto import LotCostWithOpenOrdersResult
from src.modules.fulfillment.application.dto.production_cost_dto import MachineCostsResult
from src.modules.fulfillment.application.dto.production_cost_dto import MadeItemCostResult
from src.modules.fulfillment.application.dto.production_cost_dto import ProductionOrderCostResult
from src.modules.fulfillment.application.dto.production_cost_dto import ProjectCostResult
from src.modules.fulfillment.application.use_cases.production_cost.get_expected_made_item_cost import (
    GetExpectedMadeItemCost,
)
from src.modules.fulfillment.application.use_cases.production_cost.get_lot_cost import GetLotCost
from src.modules.fulfillment.application.use_cases.production_cost.get_machine_costs import (
    GetMachineCosts,
)
from src.modules.fulfillment.application.use_cases.production_cost.get_made_item_cost import (
    GetMadeItemCost,
)
from src.modules.fulfillment.application.use_cases.production_cost.get_production_order_cost import (
    GetProductionOrderCost,
)
from src.modules.fulfillment.application.use_cases.production_cost.get_project_cost import (
    GetProjectCost,
)
from src.modules.platform.adapters.inbound.api.auth_deps import get_current_active_user
from src.modules.platform.domain.entities.user import User

router = APIRouter()


@router.get("/lots/{lot_id}", response_model=LotCostWithOpenOrdersResult)
async def read_lot_cost(
    lot_id: int,
    current_user: User = Depends(get_current_active_user),
    use_case: GetLotCost = Depends(get_lot_cost_use_case),
) -> LotCostWithOpenOrdersResult:
    """What a lot cost so far: material, external work, machine and labour, and
    what its open orders are expected to cost."""
    return await use_case.execute(current_user, lot_id)


@router.get("/made-items/{made_item_id}", response_model=MadeItemCostResult)
async def read_made_item_cost(
    made_item_id: int,
    current_user: User = Depends(get_current_active_user),
    use_case: GetMadeItemCost = Depends(get_made_item_cost_use_case),
) -> MadeItemCostResult:
    """What a made item revision cost: each lot, all finished lots, and engineering."""
    return await use_case.execute(current_user, made_item_id)


@router.get("/made-items/{made_item_id}/expected", response_model=ExpectedMadeItemCostResult)
async def read_expected_made_item_cost(
    made_item_id: int,
    quantity: int = Query(default=1, ge=1, le=1_000_000),
    current_user: User = Depends(get_current_active_user),
    use_case: GetExpectedMadeItemCost = Depends(get_expected_made_item_cost_use_case),
) -> ExpectedMadeItemCostResult:
    """What a lot of this many pieces would cost if it were made today."""
    return await use_case.execute(current_user, made_item_id, quantity)


@router.get("/production-orders/{order_id}", response_model=ProductionOrderCostResult)
async def read_production_order_cost(
    order_id: int,
    current_user: User = Depends(get_current_active_user),
    use_case: GetProductionOrderCost = Depends(get_production_order_cost_use_case),
) -> ProductionOrderCostResult:
    """What a completed order cost, or what an open one is expected to cost."""
    return await use_case.execute(current_user, order_id)


@router.get("/projects/{project_id}", response_model=ProjectCostResult)
async def read_project_cost(
    project_id: int,
    current_user: User = Depends(get_current_active_user),
    use_case: GetProjectCost = Depends(get_project_cost_use_case),
) -> ProjectCostResult:
    """What the in-house work on a project cost so far."""
    return await use_case.execute(current_user, project_id)


@router.get("/machines", response_model=MachineCostsResult)
async def read_machine_costs(
    params: MachineCostFilterParams = Depends(),
    current_user: User = Depends(get_current_active_user),
    use_case: GetMachineCosts = Depends(get_machine_costs_use_case),
) -> MachineCostsResult:
    """What the orders completed in a period cost, per machine and month."""
    return await use_case.execute(current_user, params.to_scope())
