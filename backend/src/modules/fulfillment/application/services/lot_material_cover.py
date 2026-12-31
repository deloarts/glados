"""
The material gate of a lot's first position, which every booking and every
start check asks the same way: how many pieces the position can process in
total, from our material that arrived and, on a position shared with a
supplier, from the supplier's own (lot_material_rules.material_cover).
"""

from src.modules.fulfillment.domain.entities.lot_position import LotPosition
from src.modules.fulfillment.domain.entities.production_lot import ProductionLot
from src.modules.fulfillment.domain.services.lot_rules import draws_on_our_material
from src.modules.fulfillment.ports.outbound.repositories.production_lot_repository import (
    IProductionLotRepository,
)


async def material_available(
    lots: IProductionLotRepository, lot: ProductionLot, position: LotPosition
) -> float | None:
    """The pieces `position` can process in total from the material that is
    there, or None for a position our material does not bound. A booking
    calls it on the lot it locked."""
    if not draws_on_our_material(lot, position):
        return None
    return (await lots.get_material_covers([lot]))[lot.id].available
