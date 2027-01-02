"""Reads what the in-house work on one project cost so far. Needs read:costs."""

from src.modules.fulfillment.application.dto.production_cost_dto import ProjectCostResult
from src.modules.fulfillment.ports.outbound.repositories.production_order_cost_repository import (
    IProductionOrderCostRepository,
)
from src.modules.platform.application.services.lookup import found_or_raise
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.services.cost_permission_rules import assert_can_read_costs
from src.modules.workspace.domain.errors import ProjectNotFoundError
from src.modules.workspace.ports.outbound.workspace_queries import IProjectQueries


class GetProjectCost:
    def __init__(self, projects: IProjectQueries, costs: IProductionOrderCostRepository) -> None:
        self._projects = projects
        self._costs = costs

    async def execute(self, actor: User, project_id: int) -> ProjectCostResult:
        assert_can_read_costs(actor)
        found_or_raise(
            await self._projects.get_by_id(project_id),
            ProjectNotFoundError,
            f"Project {project_id} not found.",
        )
        sums = await self._costs.get_project_sums(project_id)
        return ProjectCostResult(
            project_id=project_id,
            machine=sums.machine,
            labour=sums.labour,
            total=sums.machine + sums.labour,
            completed_orders=sums.completed_orders,
            uncosted_orders=sums.uncosted_orders,
        )
