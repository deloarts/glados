"""Use case factories of what production cost."""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.catalogue.adapters.inbound.api.deps.repositories import get_fabrication_method_repo
from src.modules.catalogue.adapters.inbound.api.deps.repositories import get_inspection_method_repo
from src.modules.catalogue.adapters.inbound.api.deps.repositories import get_made_item_repo
from src.modules.catalogue.ports.outbound.catalogue_queries import IMadeItemQueries
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import get_cost_rate_repo
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import get_engineering_time_repo
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import (
    get_fulfillment_settings_repo,
)
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import (
    get_learned_estimate_sample_repo,
)
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import get_order_item_repo
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import get_order_repo
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import get_person_planning_repo
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import get_production_lot_repo
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import (
    get_production_machine_repo,
)
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import (
    get_production_order_cost_repo,
)
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import get_production_order_repo
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import (
    get_source_item_allocation_repo,
)
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import (
    get_source_item_demand_repo,
)
from src.modules.fulfillment.application.services.lot_costs import LotCosts
from src.modules.fulfillment.application.services.made_item_projections import MadeItemProjections
from src.modules.fulfillment.application.services.planned_order_costs import PlannedOrderCosts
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
from src.modules.fulfillment.ports.outbound.fulfillment_settings_repository import (
    IFulfillmentSettingsRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.engineering_time_repository import (
    IEngineeringTimeRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_lot_repository import (
    IProductionLotRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_machine_repository import (
    IProductionMachineRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_order_cost_repository import (
    IProductionOrderCostRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_order_repository import (
    IProductionOrderRepository,
)
from src.modules.platform.adapters.inbound.api.deps.database import get_db
from src.modules.workspace.adapters.inbound.api.deps.repositories import get_project_repo
from src.modules.workspace.ports.outbound.workspace_queries import IProjectQueries


def get_lot_costs(db: AsyncSession = Depends(get_db, scope="function")) -> LotCosts:
    return LotCosts(
        get_source_item_demand_repo(db),
        get_source_item_allocation_repo(db),
        get_order_repo(db),
        get_order_item_repo(db),
        get_production_order_repo(db),
        get_production_order_cost_repo(db),
    )


def get_planned_order_costs(
    db: AsyncSession = Depends(get_db, scope="function"),
) -> PlannedOrderCosts:
    return PlannedOrderCosts(
        get_cost_rate_repo(db),
        get_person_planning_repo(db),
        get_production_lot_repo(db),
        get_fulfillment_settings_repo(db),
    )


def get_lot_cost_use_case(
    lots: IProductionLotRepository = Depends(get_production_lot_repo),
    orders: IProductionOrderRepository = Depends(get_production_order_repo),
    costs: LotCosts = Depends(get_lot_costs),
    planned: PlannedOrderCosts = Depends(get_planned_order_costs),
) -> GetLotCost:
    return GetLotCost(lots, orders, costs, planned)


def get_production_order_cost_use_case(
    db: AsyncSession = Depends(get_db, scope="function"),
    planned: PlannedOrderCosts = Depends(get_planned_order_costs),
) -> GetProductionOrderCost:
    return GetProductionOrderCost(
        get_production_order_repo(db),
        get_production_order_cost_repo(db),
        get_learned_estimate_sample_repo(db),
        get_cost_rate_repo(db),
        planned,
        get_fulfillment_settings_repo(db),
    )


def get_project_cost_use_case(
    projects: IProjectQueries = Depends(get_project_repo),
    costs: IProductionOrderCostRepository = Depends(get_production_order_cost_repo),
) -> GetProjectCost:
    return GetProjectCost(projects, costs)


def get_machine_costs_use_case(
    costs: IProductionOrderCostRepository = Depends(get_production_order_cost_repo),
    machines: IProductionMachineRepository = Depends(get_production_machine_repo),
    settings: IFulfillmentSettingsRepository = Depends(get_fulfillment_settings_repo),
) -> GetMachineCosts:
    return GetMachineCosts(costs, machines, settings)


def get_made_item_cost_use_case(
    made_items: IMadeItemQueries = Depends(get_made_item_repo),
    lots: IProductionLotRepository = Depends(get_production_lot_repo),
    engineering: IEngineeringTimeRepository = Depends(get_engineering_time_repo),
    costs: LotCosts = Depends(get_lot_costs),
) -> GetMadeItemCost:
    return GetMadeItemCost(made_items, lots, engineering, costs)


def get_expected_made_item_cost_use_case(
    db: AsyncSession = Depends(get_db, scope="function"),
    made_items: IMadeItemQueries = Depends(get_made_item_repo),
) -> GetExpectedMadeItemCost:
    return GetExpectedMadeItemCost(
        made_items,
        MadeItemProjections(
            get_fabrication_method_repo(db),
            get_inspection_method_repo(db),
            get_production_lot_repo(db),
            get_production_order_repo(db),
            get_order_item_repo(db),
            get_production_machine_repo(db),
            get_person_planning_repo(db),
            get_cost_rate_repo(db),
            get_fulfillment_settings_repo(db),
        ),
    )
