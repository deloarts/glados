"""
Sets how hard the planner expects a lot position's part to be. Learned
estimates key on it, and the operator's assessed complexity is later held
against it. It is a structure edit, so it follows the lot's structure rule:
`write:lots` at any status that allows one.
"""

from src.modules.fulfillment.application.dto.production_lot_dto import LotPositionResult
from src.modules.fulfillment.application.mappers.production_lot_mapper import LotPositionMapper
from src.modules.fulfillment.domain.errors import LotNotFoundError
from src.modules.fulfillment.domain.errors import LotPositionNotFoundError
from src.modules.fulfillment.domain.services.lot_rules import LotRules
from src.modules.fulfillment.domain.value_objects.production_status import ComplexityClass
from src.modules.fulfillment.ports.outbound.repositories.production_lot_repository import (
    IProductionLotRepository,
)
from src.modules.platform.domain.entities.user import User
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork


class SetLotPositionComplexity:
    def __init__(self, lot_repo: IProductionLotRepository, *, uow: IUnitOfWork) -> None:
        self._lots = lot_repo
        self._uow = uow

    async def execute(
        self, actor: User, lot_id: int, position_id: int, complexity: ComplexityClass | None
    ) -> LotPositionResult:
        LotRules.assert_can_set_expected_complexity(actor)
        lot = await self._lots.get_by_id(lot_id)
        if lot is None:
            raise LotNotFoundError(f"Production lot {lot_id} not found.")
        LotRules.assert_can_edit_structure(actor, lot)
        position = next((p for p in lot.positions if p.id == position_id), None)
        if position is None:
            raise LotPositionNotFoundError(
                f"Position {position_id} not found on production lot {lot_id}."
            )
        position.expected_complexity = complexity
        position.changed_by_id = actor.id
        saved = await self._lots.save_position(position)
        await self._uow.commit()
        return LotPositionMapper.to_result(saved)
