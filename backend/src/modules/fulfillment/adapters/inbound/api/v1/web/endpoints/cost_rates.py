"""
Hourly cost rates of machines and labour. Reading needs read:costs and
changing write:cost_rates, both checked in the use cases.
"""

from typing import Annotated

from fastapi import Depends
from fastapi import Query
from fastapi import status
from fastapi.routing import APIRouter

from src.modules.fulfillment.adapters.inbound.api.deps.cost_rates import get_cost_rates_use_case
from src.modules.fulfillment.adapters.inbound.api.deps.cost_rates import (
    get_create_cost_rate_use_case,
)
from src.modules.fulfillment.adapters.inbound.api.deps.cost_rates import (
    get_current_cost_rates_use_case,
)
from src.modules.fulfillment.adapters.inbound.api.deps.cost_rates import (
    get_delete_cost_rate_use_case,
)
from src.modules.fulfillment.adapters.inbound.api.deps.cost_rates import (
    get_update_cost_rate_use_case,
)
from src.modules.fulfillment.adapters.inbound.api.schemas.cost_rate_schema import (
    CostRateCreateRequest,
)
from src.modules.fulfillment.adapters.inbound.api.schemas.cost_rate_schema import CostRateResponse
from src.modules.fulfillment.adapters.inbound.api.schemas.cost_rate_schema import (
    CostRateUpdateRequest,
)
from src.modules.fulfillment.adapters.inbound.api.schemas.cost_rate_schema import (
    CurrentCostRatesResponse,
)
from src.modules.fulfillment.application.dto.cost_rate_dto import CostRateResult
from src.modules.fulfillment.application.dto.cost_rate_dto import CreateCostRateCommand
from src.modules.fulfillment.application.dto.cost_rate_dto import CurrentCostRatesResult
from src.modules.fulfillment.application.dto.cost_rate_dto import UpdateCostRateCommand
from src.modules.fulfillment.application.use_cases.cost_rate.cost_rates import CreateCostRate
from src.modules.fulfillment.application.use_cases.cost_rate.cost_rates import DeleteCostRate
from src.modules.fulfillment.application.use_cases.cost_rate.cost_rates import GetCostRates
from src.modules.fulfillment.application.use_cases.cost_rate.cost_rates import GetCurrentCostRates
from src.modules.fulfillment.application.use_cases.cost_rate.cost_rates import UpdateCostRate
from src.modules.fulfillment.domain.value_objects.cost_rate_kind import CostRateKind
from src.modules.platform.adapters.inbound.api.auth_deps import get_current_active_user
from src.modules.platform.domain.entities.user import User

router = APIRouter()


@router.get("/", response_model=list[CostRateResponse])
async def read_cost_rates(
    kind: Annotated[CostRateKind, Query()],
    machine_id: Annotated[int | None, Query()] = None,
    current_user: User = Depends(get_current_active_user),
    use_case: GetCostRates = Depends(get_cost_rates_use_case),
) -> list[CostRateResult]:
    """The rates of one machine or kind of labour, newest start first."""
    return await use_case.execute(current_user, kind, machine_id)


@router.get("/current", response_model=CurrentCostRatesResponse)
async def read_current_cost_rates(
    current_user: User = Depends(get_current_active_user),
    use_case: GetCurrentCostRates = Depends(get_current_cost_rates_use_case),
) -> CurrentCostRatesResult:
    """What an hour of each machine and kind of labour costs today."""
    return await use_case.execute(current_user)


@router.post("/", response_model=CostRateResponse, status_code=status.HTTP_201_CREATED)
async def create_cost_rate(
    payload: CostRateCreateRequest,
    current_user: User = Depends(get_current_active_user),
    use_case: CreateCostRate = Depends(get_create_cost_rate_use_case),
) -> CostRateResult:
    return await use_case.execute(current_user, CreateCostRateCommand(**payload.model_dump()))


@router.put("/{rate_id}", response_model=CostRateResponse)
async def update_cost_rate(
    rate_id: int,
    payload: CostRateUpdateRequest,
    current_user: User = Depends(get_current_active_user),
    use_case: UpdateCostRate = Depends(get_update_cost_rate_use_case),
) -> CostRateResult:
    return await use_case.execute(
        current_user, rate_id, UpdateCostRateCommand(**payload.model_dump())
    )


@router.delete("/{rate_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_cost_rate(
    rate_id: int,
    current_user: User = Depends(get_current_active_user),
    use_case: DeleteCostRate = Depends(get_delete_cost_rate_use_case),
) -> None:
    await use_case.execute(current_user, rate_id)
