"""Use case factories of the learned estimates."""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.catalogue.adapters.inbound.api.deps.repositories import get_made_item_repo
from src.modules.catalogue.ports.outbound.catalogue_queries import IMadeItemQueries
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import (
    get_fulfillment_settings_repo,
)
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import (
    get_learned_estimate_sample_repo,
)
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import get_machine_calendar_repo
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import get_person_planning_repo
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import get_production_lot_repo
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import get_production_order_repo
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import get_shift_repo
from src.modules.fulfillment.application.use_cases.learning.learned_estimates import (
    GetLearningReport,
)
from src.modules.fulfillment.application.use_cases.learning.learned_estimates import (
    GetLotLearnedEstimates,
)
from src.modules.fulfillment.application.use_cases.learning.learned_estimates import (
    GetMadeItemLearnedEstimates,
)
from src.modules.fulfillment.application.use_cases.learning.learned_estimates import (
    GetOrderLearnedEstimate,
)
from src.modules.fulfillment.application.use_cases.learning.learned_estimates import (
    GetProjectTimeAgainstSold,
)
from src.modules.fulfillment.application.use_cases.learning.sync_learned_estimate_samples import (
    SyncLearnedEstimateSamples,
)
from src.modules.fulfillment.ports.outbound.fulfillment_settings_repository import (
    IFulfillmentSettingsRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.learned_estimate_sample_repository import (
    ILearnedEstimateSampleRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_lot_repository import (
    IProductionLotRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_order_repository import (
    IProductionOrderRepository,
)
from src.modules.platform.adapters.inbound.api.deps.database import get_unit_of_work
from src.modules.workspace.adapters.inbound.api.deps.repositories import get_project_repo
from src.modules.workspace.ports.outbound.workspace_queries import IProjectQueries


def get_lot_learned_estimates_use_case(
    samples: ILearnedEstimateSampleRepository = Depends(get_learned_estimate_sample_repo),
    settings: IFulfillmentSettingsRepository = Depends(get_fulfillment_settings_repo),
    lots: IProductionLotRepository = Depends(get_production_lot_repo),
    made_items: IMadeItemQueries = Depends(get_made_item_repo),
) -> GetLotLearnedEstimates:
    return GetLotLearnedEstimates(samples, settings, lots, made_items)


def get_order_learned_estimate_use_case(
    samples: ILearnedEstimateSampleRepository = Depends(get_learned_estimate_sample_repo),
    settings: IFulfillmentSettingsRepository = Depends(get_fulfillment_settings_repo),
    orders: IProductionOrderRepository = Depends(get_production_order_repo),
    lots: IProductionLotRepository = Depends(get_production_lot_repo),
    made_items: IMadeItemQueries = Depends(get_made_item_repo),
) -> GetOrderLearnedEstimate:
    return GetOrderLearnedEstimate(samples, settings, orders, lots, made_items)


def get_made_item_learned_estimates_use_case(
    samples: ILearnedEstimateSampleRepository = Depends(get_learned_estimate_sample_repo),
    settings: IFulfillmentSettingsRepository = Depends(get_fulfillment_settings_repo),
    made_items: IMadeItemQueries = Depends(get_made_item_repo),
) -> GetMadeItemLearnedEstimates:
    return GetMadeItemLearnedEstimates(samples, settings, made_items)


def get_learning_report_use_case(
    samples: ILearnedEstimateSampleRepository = Depends(get_learned_estimate_sample_repo),
    settings: IFulfillmentSettingsRepository = Depends(get_fulfillment_settings_repo),
) -> GetLearningReport:
    return GetLearningReport(samples, settings)


def get_project_time_against_sold_use_case(
    samples: ILearnedEstimateSampleRepository = Depends(get_learned_estimate_sample_repo),
    projects: IProjectQueries = Depends(get_project_repo),
) -> GetProjectTimeAgainstSold:
    return GetProjectTimeAgainstSold(samples, projects)


def build_sync_learned_estimate_samples(db: AsyncSession) -> SyncLearnedEstimateSamples:
    """The sample sync on one session, for the background job that runs it."""
    return SyncLearnedEstimateSamples(
        get_learned_estimate_sample_repo(db),
        get_production_order_repo(db),
        get_production_lot_repo(db),
        get_made_item_repo(db),
        get_machine_calendar_repo(db),
        get_fulfillment_settings_repo(db),
        get_person_planning_repo(db),
        get_shift_repo(db),
        uow=get_unit_of_work(db),
    )
