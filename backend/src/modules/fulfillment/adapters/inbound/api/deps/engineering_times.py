"""Use case factories of the engineering time of the made items."""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.catalogue.adapters.inbound.api.deps.repositories import get_made_item_repo
from src.modules.catalogue.ports.outbound.catalogue_queries import IMadeItemQueries
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import get_cost_rate_repo
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import get_engineering_time_repo
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import (
    get_fulfillment_settings_repo,
)
from src.modules.fulfillment.application.use_cases.engineering_time.engineering_times import (
    CostEngineeringTimes,
)
from src.modules.fulfillment.application.use_cases.engineering_time.engineering_times import (
    CreateEngineeringTime,
)
from src.modules.fulfillment.application.use_cases.engineering_time.engineering_times import (
    DeleteEngineeringTime,
)
from src.modules.fulfillment.application.use_cases.engineering_time.engineering_times import (
    GetEngineeringTimes,
)
from src.modules.fulfillment.application.use_cases.engineering_time.engineering_times import (
    UpdateEngineeringTime,
)
from src.modules.fulfillment.ports.outbound.fulfillment_settings_repository import (
    IFulfillmentSettingsRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.cost_rate_repository import (
    ICostRateRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.engineering_time_repository import (
    IEngineeringTimeRepository,
)
from src.modules.platform.adapters.inbound.api.deps.database import get_unit_of_work
from src.modules.platform.adapters.inbound.api.deps.repositories import get_user_repo
from src.modules.platform.ports.outbound.repositories.user_repository import IUserRepository
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork


def get_engineering_times_use_case(
    entries: IEngineeringTimeRepository = Depends(get_engineering_time_repo),
) -> GetEngineeringTimes:
    return GetEngineeringTimes(entries)


def get_create_engineering_time_use_case(
    entries: IEngineeringTimeRepository = Depends(get_engineering_time_repo),
    rates: ICostRateRepository = Depends(get_cost_rate_repo),
    users: IUserRepository = Depends(get_user_repo),
    settings: IFulfillmentSettingsRepository = Depends(get_fulfillment_settings_repo),
    made_items: IMadeItemQueries = Depends(get_made_item_repo),
    uow: IUnitOfWork = Depends(get_unit_of_work),
) -> CreateEngineeringTime:
    return CreateEngineeringTime(entries, rates, users, settings, made_items, uow=uow)


def get_update_engineering_time_use_case(
    entries: IEngineeringTimeRepository = Depends(get_engineering_time_repo),
    rates: ICostRateRepository = Depends(get_cost_rate_repo),
    users: IUserRepository = Depends(get_user_repo),
    settings: IFulfillmentSettingsRepository = Depends(get_fulfillment_settings_repo),
    uow: IUnitOfWork = Depends(get_unit_of_work),
) -> UpdateEngineeringTime:
    return UpdateEngineeringTime(entries, rates, users, settings, uow=uow)


def get_delete_engineering_time_use_case(
    entries: IEngineeringTimeRepository = Depends(get_engineering_time_repo),
    rates: ICostRateRepository = Depends(get_cost_rate_repo),
    users: IUserRepository = Depends(get_user_repo),
    settings: IFulfillmentSettingsRepository = Depends(get_fulfillment_settings_repo),
    uow: IUnitOfWork = Depends(get_unit_of_work),
) -> DeleteEngineeringTime:
    return DeleteEngineeringTime(entries, rates, users, settings, uow=uow)


def build_cost_engineering_times(db: AsyncSession) -> CostEngineeringTimes:
    """The cost pass on one session, for the background job that runs it."""
    return CostEngineeringTimes(
        get_engineering_time_repo(db), get_cost_rate_repo(db), uow=get_unit_of_work(db)
    )
