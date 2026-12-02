"""
Web routes of the learned estimates: per lot, order and made item, the KPI
report, and a project's time against what was sold. Reading needs a
signed-in user.
"""

from fastapi import Depends
from fastapi.routing import APIRouter

from src.modules.fulfillment.adapters.inbound.api.deps.learning import get_learning_report_use_case
from src.modules.fulfillment.adapters.inbound.api.deps.learning import (
    get_lot_learned_estimates_use_case,
)
from src.modules.fulfillment.adapters.inbound.api.deps.learning import (
    get_made_item_learned_estimates_use_case,
)
from src.modules.fulfillment.adapters.inbound.api.deps.learning import (
    get_order_learned_estimate_use_case,
)
from src.modules.fulfillment.adapters.inbound.api.deps.learning import (
    get_project_time_against_sold_use_case,
)
from src.modules.fulfillment.adapters.inbound.api.schemas.learning_schema import (
    LearningReportResponse,
)
from src.modules.fulfillment.adapters.inbound.api.schemas.learning_schema import (
    LotLearnedEstimatesResponse,
)
from src.modules.fulfillment.adapters.inbound.api.schemas.learning_schema import (
    MadeItemLearnedEstimatesResponse,
)
from src.modules.fulfillment.adapters.inbound.api.schemas.learning_schema import (
    OrderLearnedEstimateResponse,
)
from src.modules.fulfillment.adapters.inbound.api.schemas.learning_schema import (
    ProjectTimeAgainstSoldResponse,
)
from src.modules.fulfillment.application.dto.learning_dto import LearningReportResult
from src.modules.fulfillment.application.dto.learning_dto import LotLearnedEstimatesResult
from src.modules.fulfillment.application.dto.learning_dto import MadeItemLearnedEstimatesResult
from src.modules.fulfillment.application.dto.learning_dto import OrderLearnedEstimateResult
from src.modules.fulfillment.application.dto.learning_dto import ProjectTimeAgainstSoldResult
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
from src.modules.platform.adapters.inbound.api.auth_deps import get_current_active_user
from src.modules.platform.domain.entities.user import User

router = APIRouter()


@router.get("/report", response_model=LearningReportResponse)
async def read_learning_report(
    _: User = Depends(get_current_active_user),
    use_case: GetLearningReport = Depends(get_learning_report_use_case),
) -> LearningReportResult:
    return await use_case.execute()


@router.get("/lots/{lot_id}", response_model=LotLearnedEstimatesResponse)
async def read_lot_learned_estimates(
    lot_id: int,
    _: User = Depends(get_current_active_user),
    use_case: GetLotLearnedEstimates = Depends(get_lot_learned_estimates_use_case),
) -> LotLearnedEstimatesResult:
    return await use_case.execute(lot_id)


@router.get("/orders/{order_id}", response_model=OrderLearnedEstimateResponse)
async def read_order_learned_estimate(
    order_id: int,
    _: User = Depends(get_current_active_user),
    use_case: GetOrderLearnedEstimate = Depends(get_order_learned_estimate_use_case),
) -> OrderLearnedEstimateResult:
    return await use_case.execute(order_id)


@router.get("/made-items/{made_item_id}", response_model=MadeItemLearnedEstimatesResponse)
async def read_made_item_learned_estimates(
    made_item_id: int,
    _: User = Depends(get_current_active_user),
    use_case: GetMadeItemLearnedEstimates = Depends(get_made_item_learned_estimates_use_case),
) -> MadeItemLearnedEstimatesResult:
    return await use_case.execute(made_item_id)


@router.get("/projects/{project_id}", response_model=ProjectTimeAgainstSoldResponse)
async def read_project_time_against_sold(
    project_id: int,
    _: User = Depends(get_current_active_user),
    use_case: GetProjectTimeAgainstSold = Depends(get_project_time_against_sold_use_case),
) -> ProjectTimeAgainstSoldResult:
    return await use_case.execute(project_id)
