"""
Batched read of the evidence files of many production orders, for the
Evidence column of the production orders list, which would otherwise issue
one GET /production-orders/{order_id}/files per row.

Routes (under /production-orders-files):
  GET /, files for many orders at once (url=None when storage disabled)

A prefix of its own, since GET /production-orders/{order_id} would take a
flat /files path under its prefix for an id. It requires write:inspections
like every other evidence route, checked inside the use case.
"""

from typing import Annotated

from fastapi import Depends
from fastapi import Query
from fastapi.routing import APIRouter

from src.modules.fulfillment.adapters.inbound.api.deps.production import (
    get_production_order_files_use_case,
)
from src.modules.fulfillment.adapters.inbound.api.schemas.production_order_file_schema import (
    ProductionOrderFileResponse,
)
from src.modules.fulfillment.application.dto.production_order_file_dto import (
    ProductionOrderFileResult,
)
from src.modules.fulfillment.application.use_cases.production_order.get_production_order_files import (
    GetProductionOrderFiles,
)
from src.modules.platform.adapters.inbound.api.auth_deps import get_current_active_user
from src.modules.platform.domain.entities.user import User

router = APIRouter()


# Unpaginated: an order holds a handful of files and item_ids is capped.
@router.get("/", response_model=list[ProductionOrderFileResponse])
async def list_files_for_orders(
    item_ids: Annotated[list[int], Query(min_length=1, max_length=200)],
    actor: User = Depends(get_current_active_user),
    use_case: GetProductionOrderFiles = Depends(get_production_order_files_use_case),
) -> list[ProductionOrderFileResult]:
    return await use_case.execute_many(actor=actor, order_ids=item_ids)
