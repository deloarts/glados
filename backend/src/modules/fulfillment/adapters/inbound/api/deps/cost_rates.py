"""Use case factories of the hourly cost rates."""

from fastapi import Depends

from src.modules.fulfillment.adapters.inbound.api.deps.repositories import get_cost_rate_repo
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import (
    get_fulfillment_settings_repo,
)
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import get_person_planning_repo
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import (
    get_production_machine_repo,
)
from src.modules.fulfillment.application.use_cases.cost_rate.cost_rates import CreateCostRate
from src.modules.fulfillment.application.use_cases.cost_rate.cost_rates import DeleteCostRate
from src.modules.fulfillment.application.use_cases.cost_rate.cost_rates import GetCostRates
from src.modules.fulfillment.application.use_cases.cost_rate.cost_rates import GetCurrentCostRates
from src.modules.fulfillment.application.use_cases.cost_rate.cost_rates import UpdateCostRate
from src.modules.fulfillment.ports.outbound.fulfillment_settings_repository import (
    IFulfillmentSettingsRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.cost_rate_repository import (
    ICostRateRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.person_planning_repository import (
    IPersonPlanningRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_machine_repository import (
    IProductionMachineRepository,
)
from src.modules.platform.adapters.inbound.api.deps.database import get_unit_of_work
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork


def get_cost_rates_use_case(
    rates: ICostRateRepository = Depends(get_cost_rate_repo),
) -> GetCostRates:
    return GetCostRates(rates)


def get_current_cost_rates_use_case(
    rates: ICostRateRepository = Depends(get_cost_rate_repo),
    planning: IPersonPlanningRepository = Depends(get_person_planning_repo),
    settings: IFulfillmentSettingsRepository = Depends(get_fulfillment_settings_repo),
) -> GetCurrentCostRates:
    return GetCurrentCostRates(rates, planning, settings)


def get_create_cost_rate_use_case(
    rates: ICostRateRepository = Depends(get_cost_rate_repo),
    machines: IProductionMachineRepository = Depends(get_production_machine_repo),
    uow: IUnitOfWork = Depends(get_unit_of_work),
) -> CreateCostRate:
    return CreateCostRate(rates, machines, uow=uow)


def get_update_cost_rate_use_case(
    rates: ICostRateRepository = Depends(get_cost_rate_repo),
    uow: IUnitOfWork = Depends(get_unit_of_work),
) -> UpdateCostRate:
    return UpdateCostRate(rates, uow=uow)


def get_delete_cost_rate_use_case(
    rates: ICostRateRepository = Depends(get_cost_rate_repo),
    uow: IUnitOfWork = Depends(get_unit_of_work),
) -> DeleteCostRate:
    return DeleteCostRate(rates, uow=uow)
