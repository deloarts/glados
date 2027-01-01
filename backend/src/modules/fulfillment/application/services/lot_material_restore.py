"""
Gives lots their material need back when the production setting
external_first_step_needs_no_material is turned off. A lot awaiting its first
step, or sourced by the supplier of that step, then needs our material again
and starts over as a new lot would: pending while its source item waits for
approval, otherwise with a demand for what it still lacks
(lot_material_demand.demand_missing_material). A lot whose first position is
shared with a supplier demanded only the pieces made in house, and now needs
the material of the whole position: its demand grows, or, when that one arrived
whole already, a second one asks for the rest.

The demand restores the lot's own material need, which it had before the
setting took it away, so it is not new work and needs no active project.
The lots are locked through the reconciler's lock plan before they are read
again, and the reconciler derives the new demands; the caller commits.
"""

from datetime import datetime

from src.modules.fulfillment.application.services.lifecycle_reconciler import LifecycleReconciler
from src.modules.fulfillment.application.services.lot_material_demand import LineRelease
from src.modules.fulfillment.application.services.lot_material_demand import LotMaterialDemand
from src.modules.fulfillment.application.services.lot_material_demand import arrived_whole
from src.modules.fulfillment.application.services.lot_material_demand import demand_missing_material
from src.modules.fulfillment.domain.entities.production_lot import ProductionLot
from src.modules.fulfillment.domain.services.lot_material_rules import MaterialSupply
from src.modules.fulfillment.domain.services.lot_material_rules import counts_pieces
from src.modules.fulfillment.domain.services.lot_material_rules import covered_pieces
from src.modules.fulfillment.domain.services.lot_material_rules import first_position
from src.modules.fulfillment.domain.services.lot_material_rules import initial_status
from src.modules.fulfillment.domain.services.lot_material_rules import pieces_from_our_material
from src.modules.fulfillment.domain.value_objects.lifecycle_aggregate import LifecycleAggregate
from src.modules.fulfillment.domain.value_objects.lot_status import TERMINAL_LOT_STATUSES
from src.modules.fulfillment.domain.value_objects.lot_status import LotPositionKind
from src.modules.fulfillment.domain.value_objects.source_approval_status import (
    SUPPLIER_MATERIAL_STATUSES,
)
from src.modules.fulfillment.domain.value_objects.source_approval_status import SourceApprovalStatus
from src.modules.fulfillment.domain.value_objects.source_item_demand_status import (
    LIVE_SOURCE_DEMAND_STATUSES,
)
from src.modules.fulfillment.ports.outbound.repositories.production_lot_repository import (
    IProductionLotRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_lot_repository import (
    LotFilterDto,
)
from src.modules.fulfillment.ports.outbound.repositories.source_item_demand_repository import (
    ISourceItemAllocationRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.source_item_demand_repository import (
    ISourceItemDemandRepository,
)
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.services.quantities import quantity_gt
from src.shared_kernel.domain.services.changelog_service import append_changelog

RESTORE_REASON = "external first step no longer brings the material"


class RestoreLotMaterial:
    """See the module docstring."""

    def __init__(
        self,
        lots: IProductionLotRepository,
        demands: ISourceItemDemandRepository,
        allocations: ISourceItemAllocationRepository,
        line_release: LineRelease,
        reconciler: LifecycleReconciler,
    ) -> None:
        self._lots = lots
        self._demands = demands
        self._allocations = allocations
        self._material = LotMaterialDemand(demands, allocations, line_release)
        self._reconciler = reconciler

    async def restore(self, actor: User, now: datetime, *, approval_required: bool) -> int:
        """Restores every live lot in a supplier material status, and every
        one that shares its first position with a supplier, and returns how
        many it restored."""
        lot_ids = await self._candidate_ids()
        shared_ids = await self._lots.get_ids_with_shared_first_position()
        wanted = sorted({*lot_ids, *shared_ids})
        if not wanted:
            return 0
        self._reconciler.touch_lots(wanted)
        self._reconciler.touch_demands(
            LifecycleAggregate.SOURCE_DEMANDS, await self._linked_demand_ids(shared_ids)
        )
        await self._reconciler.lock_touched()
        restored = 0
        for lot in await self._lots.get_by_ids(wanted, refresh=True):
            if _restorable(lot):
                await self._restore_one(actor, lot, now, approval_required=approval_required)
                restored += 1
            elif await self._demand_whole_position(actor, lot, now):
                restored += 1
        await self._reconciler.run(actor, now, reason=RESTORE_REASON)
        return restored

    async def _candidate_ids(self) -> list[int]:
        ids: set[int] = set()
        for status in sorted(SUPPLIER_MATERIAL_STATUSES):
            _, lots = await self._lots.get_multi(LotFilterDto(source_approval_status=status))
            ids.update(lot.id for lot in lots if _restorable(lot))
        return sorted(ids)

    async def _linked_demand_ids(self, lot_ids: list[int]) -> list[int]:
        lots = await self._lots.get_by_ids(lot_ids, facts_only=True) if lot_ids else []
        return sorted(lot.input_demand_id for lot in lots if lot.input_demand_id is not None)

    async def _demand_whole_position(self, actor: User, lot: ProductionLot, now: datetime) -> bool:
        """Brings the demand of a lot with a shared first position to the
        whole position, less what its other demands brought. A demand a user
        ended, or one that does not count pieces, stays as it is."""
        position = first_position(lot)
        if (
            position is None
            or position.kind != LotPositionKind.MIXED
            or lot.status in TERMINAL_LOT_STATUSES
            or lot.input_demand_id is None
        ):
            return False
        demand = await self._demands.get_by_id(lot.input_demand_id)
        if demand is None or not counts_pieces(demand.unit, demand.items_per_unit):
            return False
        materials = (await self._lots.get_materials([lot.id]))[lot.id]
        need = pieces_from_our_material(position, MaterialSupply.OURS)
        if demand.status in LIVE_SOURCE_DEMAND_STATUSES:
            others = [m for m in materials if m.demand_id != demand.id]
            quantity = need - covered_pieces(need, others, vouched=None)
            if not quantity_gt(quantity, demand.quantity):
                return False
            await self._material.resize(actor, demand, quantity, now, reason=RESTORE_REASON)
            return True
        rest = need - covered_pieces(need, materials, vouched=None)
        if not arrived_whole(demand) or not quantity_gt(rest, 0.0):
            return False
        await self._material.settle(actor, demand, now, reason=RESTORE_REASON)
        await self._demand_what_is_missing(actor, lot, pieces=rest)
        lot.changed = now
        await self._lots.save(lot)
        return True

    async def _restore_one(
        self, actor: User, lot: ProductionLot, now: datetime, *, approval_required: bool
    ) -> None:
        lot.source_approval_status = initial_status(
            MaterialSupply.OURS,
            approval_required=approval_required,
            source_is_item=lot.source_item_id is not None,
        )
        lot.changed = now
        lot.changes = append_changelog(
            lot.changes,
            actor.full_name,
            f"Material needed again ({RESTORE_REASON}); source "
            f"{lot.source_approval_status.value.replace('_', ' ')}.",
        )
        if lot.source_approval_status != SourceApprovalStatus.PENDING:
            await self._demand_what_is_missing(actor, lot)
        await self._lots.save(lot)

    async def _demand_what_is_missing(
        self, actor: User, lot: ProductionLot, *, pieces: float | None = None
    ) -> None:
        demand = await demand_missing_material(
            actor, lot, self._demands, self._allocations, pieces=pieces
        )
        if demand is not None:
            self._reconciler.touch_demands(
                LifecycleAggregate.SOURCE_DEMANDS, [demand.id], created=True
            )


def _restorable(lot: ProductionLot) -> bool:
    """A live lot in a supplier material status without a demand of its own."""
    return (
        lot.source_approval_status in SUPPLIER_MATERIAL_STATUSES
        and lot.status not in TERMINAL_LOT_STATUSES
        and lot.input_demand_id is None
    )
