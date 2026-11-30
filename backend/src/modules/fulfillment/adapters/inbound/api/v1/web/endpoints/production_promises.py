"""
The lot and project promises. Prefix `/production-promises`. Read-only:
the schedule walk keeps the stored promises current (promise_service.py),
and the lot reads carry each lot's own.
"""

from fastapi import Depends
from fastapi.routing import APIRouter

from src.modules.fulfillment.adapters.inbound.api.deps.production import (
    get_project_promise_use_case,
)
from src.modules.fulfillment.adapters.inbound.api.schemas.promise_schema import (
    ProjectPromiseResponse,
)
from src.modules.fulfillment.application.dto.promise_dto import ProjectPromiseResult
from src.modules.fulfillment.application.use_cases.production_promise.get_project_promise import (
    GetProjectPromise,
)
from src.modules.platform.adapters.inbound.api.auth_deps import get_current_active_user
from src.modules.platform.domain.entities.user import User

router = APIRouter()


@router.get("/projects/{project_id}", response_model=ProjectPromiseResponse | None)
async def read_project_promise(
    project_id: int,
    _: User = Depends(get_current_active_user),
    use_case: GetProjectPromise = Depends(get_project_promise_use_case),
) -> ProjectPromiseResult | None:
    """The "all made parts ready" promise of the project: the latest
    forecast finish over its open lots against its made-parts date. Null
    while no schedule walk has computed one, such as for a project without
    lots."""
    return await use_case.execute(project_id)
