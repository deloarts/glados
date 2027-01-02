"""Reads what one made item revision would cost if a lot of it were made
today. Needs read:costs."""

from src.modules.catalogue.domain.errors import MadeItemNotFoundError
from src.modules.catalogue.domain.value_objects.step_role import StepRole
from src.modules.catalogue.ports.outbound.catalogue_queries import IMadeItemQueries
from src.modules.fulfillment.application.dto.production_cost_dto import ExpectedMadeItemCostResult
from src.modules.fulfillment.application.dto.production_cost_dto import ExpectedRunResult
from src.modules.fulfillment.application.dto.production_cost_dto import LotPurchaseResult
from src.modules.fulfillment.application.services.made_item_projections import MadeItemProjections
from src.modules.fulfillment.domain.entities.lot_step import LotStep
from src.modules.fulfillment.domain.services.made_item_projection_rules import ProjectedRun
from src.modules.platform.application.services.lookup import found_or_raise
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.services.cost_permission_rules import assert_can_read_costs


class GetExpectedMadeItemCost:
    def __init__(self, made_items: IMadeItemQueries, projections: MadeItemProjections) -> None:
        self._made_items = made_items
        self._projections = projections

    async def execute(
        self, actor: User, made_item_id: int, quantity: int
    ) -> ExpectedMadeItemCostResult:
        assert_can_read_costs(actor)
        item = found_or_raise(
            await self._made_items.get_by_id(made_item_id),
            MadeItemNotFoundError,
            f"Made item #{made_item_id} not found.",
        )
        projection = await self._projections.read(item, quantity)
        return ExpectedMadeItemCostResult(
            made_item_id=made_item_id,
            quantity=quantity,
            runs=[_run_result(run) for run in projection.runs],
            purchase=(
                LotPurchaseResult.model_validate(projection.purchase, from_attributes=True)
                if projection.purchase
                else None
            ),
            material=projection.material,
            external_work=projection.external_work,
            machine=projection.machine,
            labour=projection.labour,
            total=projection.total,
            per_piece=projection.per_piece,
            missing=projection.missing,
        )


def _name(step: LotStep) -> dict[str, str]:
    name = (
        step.inspection_method_name
        if step.role == StepRole.INSPECTION
        else step.fabrication_method_name
    )
    return name.as_dict() if name else {}


def _run_result(run: ProjectedRun) -> ExpectedRunResult:
    minutes = run.minutes
    return ExpectedRunResult(
        steps=[_name(step) for step in run.steps],
        external=run.purchase is not None,
        machine_id=run.machine.id if run.machine else None,
        machine_name=run.machine.internal_name if run.machine else None,
        setup_minutes=minutes.setup if minutes else None,
        processing_minutes=minutes.attended + minutes.unattended if minutes else None,
        machine=run.parts.machine if run.parts else None,
        labour=run.parts.labour if run.parts else None,
        external_work=run.purchase.amount if run.purchase else None,
        gaps=list(run.gaps),
    )
