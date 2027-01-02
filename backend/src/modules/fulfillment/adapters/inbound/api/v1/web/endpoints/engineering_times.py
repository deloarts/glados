"""
Engineering time of the made item revisions. Who may read and change it is
checked in the use cases.
"""

from typing import Annotated

from fastapi import Depends
from fastapi import Query
from fastapi import status
from fastapi.routing import APIRouter

from src.modules.fulfillment.adapters.inbound.api.deps.engineering_times import (
    get_create_engineering_time_use_case,
)
from src.modules.fulfillment.adapters.inbound.api.deps.engineering_times import (
    get_delete_engineering_time_use_case,
)
from src.modules.fulfillment.adapters.inbound.api.deps.engineering_times import (
    get_engineering_times_use_case,
)
from src.modules.fulfillment.adapters.inbound.api.deps.engineering_times import (
    get_update_engineering_time_use_case,
)
from src.modules.fulfillment.adapters.inbound.api.schemas.engineering_time_schema import (
    EngineeringTimeCreateRequest,
)
from src.modules.fulfillment.adapters.inbound.api.schemas.engineering_time_schema import (
    EngineeringTimeUpdateRequest,
)
from src.modules.fulfillment.application.dto.engineering_time_dto import (
    CreateEngineeringTimeCommand,
)
from src.modules.fulfillment.application.dto.engineering_time_dto import EngineeringTimeResult
from src.modules.fulfillment.application.dto.engineering_time_dto import (
    UpdateEngineeringTimeCommand,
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
from src.modules.platform.adapters.inbound.api.auth_deps import get_current_active_user
from src.modules.platform.domain.entities.user import User

router = APIRouter()


@router.get("/", response_model=list[EngineeringTimeResult])
async def read_engineering_times(
    made_item_id: Annotated[int, Query(gt=0)],
    current_user: User = Depends(get_current_active_user),
    use_case: GetEngineeringTimes = Depends(get_engineering_times_use_case),
) -> list[EngineeringTimeResult]:
    """The entries of one made item revision, newest day first."""
    return await use_case.execute(current_user, made_item_id)


@router.post("/", response_model=EngineeringTimeResult, status_code=status.HTTP_201_CREATED)
async def create_engineering_time(
    payload: EngineeringTimeCreateRequest,
    current_user: User = Depends(get_current_active_user),
    use_case: CreateEngineeringTime = Depends(get_create_engineering_time_use_case),
) -> EngineeringTimeResult:
    return await use_case.execute(
        current_user, CreateEngineeringTimeCommand(**payload.model_dump())
    )


@router.put("/{entry_id}", response_model=EngineeringTimeResult)
async def update_engineering_time(
    entry_id: int,
    payload: EngineeringTimeUpdateRequest,
    current_user: User = Depends(get_current_active_user),
    use_case: UpdateEngineeringTime = Depends(get_update_engineering_time_use_case),
) -> EngineeringTimeResult:
    return await use_case.execute(
        current_user, entry_id, UpdateEngineeringTimeCommand(**payload.model_dump())
    )


@router.delete("/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_engineering_time(
    entry_id: int,
    current_user: User = Depends(get_current_active_user),
    use_case: DeleteEngineeringTime = Depends(get_delete_engineering_time_use_case),
) -> None:
    await use_case.execute(current_user, entry_id)
