"""
The material reads of the lot repository for the fakes that only know what
arrived for a demand (`get_raw_material_arrived_quantities`): each lot has the
one demand it links, in pieces and for the whole lot, and the real rule makes
the cover from it.
"""

from collections.abc import Sequence

from src.modules.fulfillment.domain.entities.production_lot import ProductionLot
from src.modules.fulfillment.domain.services.lot_material_rules import LotMaterial
from src.modules.fulfillment.domain.services.lot_material_rules import MaterialCover
from src.modules.fulfillment.domain.services.lot_material_rules import material_cover


class LinkedDemandMaterials:
    """Mixin; see the module docstring."""

    async def get_raw_material_arrived_quantities(self, demand_ids: list[int]) -> dict[int, float]:
        raise NotImplementedError

    async def get_materials(self, lot_ids: list[int]) -> dict[int, list[LotMaterial]]:
        return {lot_id: [] for lot_id in lot_ids}

    async def get_material_covers(self, lots: Sequence[ProductionLot]) -> dict[int, MaterialCover]:
        linked = [lot.input_demand_id for lot in lots if lot.input_demand_id is not None]
        arrived = await self.get_raw_material_arrived_quantities(linked) if linked else {}
        return {
            lot.id: material_cover(
                lot,
                [_whole_lot(lot, lot.input_demand_id, arrived[lot.input_demand_id])]
                if lot.input_demand_id is not None
                else [],
                enabled=True,
            )
            for lot in lots
        }

    async def get_ids_with_shared_first_position(self) -> list[int]:
        return []


def _whole_lot(lot: ProductionLot, demand_id: int, arrived: float) -> LotMaterial:
    return LotMaterial(
        demand_id=demand_id,
        quantity=lot.quantity,
        unit="pcs",
        items_per_unit=1.0,
        arrived=arrived,
        ended_by_hand=False,
    )
