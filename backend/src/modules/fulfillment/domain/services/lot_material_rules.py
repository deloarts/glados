"""
Whether a lot needs our raw material, decided by its first position. A
supplier who does position 1 brings the material, so the lot then needs no
source demand and has nothing to approve. Position 1 made in house needs the
material for every piece, and a MIXED position 1 only for the pieces made in
house, the rest coming from its supplier lines.

While position 1 is unassigned, its routing predicts the answer: a position
whose every step is a fabrication step with a method that is required
external is expected to go to a supplier. The prediction is only used where
nothing is committed yet, at lot creation and when position 1 becomes
unassigned again; an assignment always wins over it.

material_cover answers the other question, how many pieces of position 1 the
material that arrived is enough for. Every not canceled demand of the lot
counts, since a source switch or a supplier who takes the position over ends
a demand with the pieces that reached it. A demand in pieces covers the
pieces that arrived. A demand in metres, kilograms or packs says nothing
about pieces, so it covers the share of the open rest that arrived of it. A
demand a user marked fulfilled covers the rest, because the user said that
the material is there.

The rules are pure. CreateLot, ApproveLotSource, SwitchLotMaterialSource and
the material follow-up of the lifecycle reconciler read the lot, call them
and write what they decide. No I/O.
"""

from collections.abc import Iterable
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum
from typing import Protocol

from src.modules.catalogue.domain.value_objects.step_role import StepRole
from src.modules.fulfillment.domain.entities.lot_position import LotPosition
from src.modules.fulfillment.domain.entities.production_lot import ProductionLot
from src.modules.fulfillment.domain.services.lifecycle.facts import LotPositionFacts
from src.modules.fulfillment.domain.services.lifecycle.lot_position import live_lines
from src.modules.fulfillment.domain.value_objects.lot_status import TERMINAL_LOT_STATUSES
from src.modules.fulfillment.domain.value_objects.lot_status import LotPositionKind
from src.modules.fulfillment.domain.value_objects.order_status import OrderItemStatus
from src.modules.fulfillment.domain.value_objects.source_approval_status import (
    SUPPLIER_MATERIAL_STATUSES,
)
from src.modules.fulfillment.domain.value_objects.source_approval_status import SourceApprovalStatus
from src.modules.platform.domain.services.quantities import counts_whole_units
from src.modules.platform.domain.services.quantities import quantity_eq
from src.modules.platform.domain.services.quantities import quantity_gt


class _RoutingStep(Protocol):
    """A lot step or a made item process: its role and whether its
    fabrication method is required external."""

    @property
    def role(self) -> StepRole: ...

    @property
    def fabrication_method_required_external(self) -> bool: ...


class MaterialSupply(Enum):
    """Who brings the material of a lot's first position."""

    # INTERNAL, or unassigned without the supplier prediction.
    OURS = "ours"
    # MIXED: ours for the pieces made in house, the supplier's for the rest.
    SHARED = "shared"
    # EXTERNAL.
    SUPPLIER = "supplier"
    # Unassigned, and the routing says a supplier does it.
    SUPPLIER_EXPECTED = "supplier_expected"


class DemandAction(Enum):
    """What happens to the lot's raw material demand."""

    NONE = "none"
    # A new demand for `MaterialDecision.quantity`.
    CREATE = "create"
    # The live demand's quantity becomes `MaterialDecision.quantity`.
    RESIZE = "resize"
    # The live demand ends the way a source switch ends it: canceled when
    # nothing reached it, else fulfilled with what arrived.
    SETTLE = "settle"


@dataclass(frozen=True)
class MaterialDecision:
    """The lot's new source approval status and what its demand does."""

    status: SourceApprovalStatus
    action: DemandAction = DemandAction.NONE
    quantity: float = 0.0


def predicts_supplier_material(steps: Iterable[_RoutingStep]) -> bool:
    """Whether a first position with these steps is expected to go to a
    supplier: it has steps, and every one is a fabrication step whose method
    is required external. An inspection is always done in house."""
    steps = list(steps)
    return bool(steps) and all(
        step.role == StepRole.FABRICATION and step.fabrication_method_required_external
        for step in steps
    )


def tracks_material(lot: ProductionLot) -> bool:
    """Whether the lot's material follows its first position: it has a
    bought or source item as its material source. A rework lot's material
    is the made item it reworks, which these rules leave alone."""
    return lot.source_made_item_id is None and (
        lot.source_item_id is not None or lot.source_bought_item_id is not None
    )


def first_position_supply(kind: LotPositionKind, *, predicted: bool) -> MaterialSupply:
    """Who brings position 1's material, from its derived kind and, while it
    is unassigned, the routing's prediction."""
    if kind == LotPositionKind.EXTERNAL:
        return MaterialSupply.SUPPLIER
    if kind == LotPositionKind.MIXED:
        return MaterialSupply.SHARED
    if kind == LotPositionKind.UNASSIGNED and predicted:
        return MaterialSupply.SUPPLIER_EXPECTED
    return MaterialSupply.OURS


def supplier_share(facts: LotPositionFacts) -> float:
    """The pieces of a position its live supplier lines hold. A line closed
    short holds what arrived, so the pieces it never brought count as ours
    again. Pieces lost at the receipt are left out, because the position
    shrank by them already."""
    return sum((line.quantity - line.lost for line in live_lines(facts)), 0.0)


def in_house_need(supply: MaterialSupply, position_quantity: float, supplier: float) -> float:
    """The pieces position 1 makes from our material."""
    if supply == MaterialSupply.OURS:
        return position_quantity
    if supply == MaterialSupply.SHARED:
        return max(position_quantity - supplier, 0.0)
    return 0.0


def initial_status(
    supply: MaterialSupply, *, approval_required: bool, source_is_item: bool
) -> SourceApprovalStatus:
    """The status of a lot that gets its material source now, at creation or
    on a source switch. Only a source item is approved, and only while the
    setting asks for it."""
    if supply == MaterialSupply.SUPPLIER:
        return SourceApprovalStatus.SUPPLIER_SOURCED
    if supply == MaterialSupply.SUPPLIER_EXPECTED:
        return SourceApprovalStatus.AWAITING_FIRST_STEP
    if approval_required and source_is_item:
        return SourceApprovalStatus.PENDING
    return SourceApprovalStatus.NOT_REQUIRED


def decide_material(
    supply: MaterialSupply,
    *,
    current: SourceApprovalStatus,
    live_demand_quantity: float | None,
    need: float,
    approval_required: bool,
    source_is_item: bool,
    arrived_whole: bool = False,
) -> MaterialDecision:
    """What a change of position 1 does to the lot's status and demand.
    `live_demand_quantity` is the quantity of the lot's open, allocated or
    ordered demand, None without one. `need` is what the material of the
    lot's other demands does not cover, and `arrived_whole` says that the
    lot's demand ended because all of it arrived.

    A supplier's position 1 settles the demand. Ours, or a share of it,
    leaves a recorded decision as it is and sizes the live demand to the
    pieces made in house; a lot that needed no material until now is treated
    like a new one, which is pending approval or demands its material at
    once. A lot without a live demand that needed material before keeps
    without one, because a user ended that demand, unless it ended by
    arriving whole and the position now needs more."""
    if supply in (MaterialSupply.SUPPLIER, MaterialSupply.SUPPLIER_EXPECTED):
        status = initial_status(
            supply, approval_required=approval_required, source_is_item=source_is_item
        )
        if live_demand_quantity is not None:
            return MaterialDecision(status, DemandAction.SETTLE)
        return MaterialDecision(status)

    if current in SUPPLIER_MATERIAL_STATUSES:
        status = initial_status(
            supply, approval_required=approval_required, source_is_item=source_is_item
        )
        if live_demand_quantity is None:
            if status == SourceApprovalStatus.PENDING or not quantity_gt(need, 0.0):
                return MaterialDecision(status)
            return MaterialDecision(status, DemandAction.CREATE, need)
    else:
        status = current
    if live_demand_quantity is None:
        if arrived_whole and quantity_gt(need, 0.0):
            return MaterialDecision(status, DemandAction.CREATE, need)
        return MaterialDecision(status)
    if not quantity_gt(need, 0.0):
        return MaterialDecision(status, DemandAction.SETTLE)
    if quantity_eq(live_demand_quantity, need):
        return MaterialDecision(status)
    return MaterialDecision(status, DemandAction.RESIZE, need)


def first_position(lot: ProductionLot) -> LotPosition | None:
    """The lot's position with the lowest sequence, None without positions."""
    return min(lot.positions, key=lambda p: p.sequence, default=None)


def position_supplier_share(position: LotPosition) -> float:
    """supplier_share for a loaded position, from the live line and the
    lines closed short that the repository joins onto it."""
    live = position.order_item_status not in (None, OrderItemStatus.CANCELED)
    on_live_line = (position.order_item_quantity or 0.0) if live else 0.0
    return on_live_line + position.closed_lines_quantity - position.lines_lost_quantity


def lot_supply(lot: ProductionLot, *, enabled: bool) -> MaterialSupply:
    """Who brings the material of the lot's first position, from its stored
    kind and steps. With the setting off, or for a lot whose material these
    rules leave alone, it is always ours."""
    position = first_position(lot)
    if not enabled or position is None or not tracks_material(lot):
        return MaterialSupply.OURS
    return first_position_supply(
        position.kind, predicted=predicts_supplier_material(position.steps)
    )


def counts_pieces(unit: str, items_per_unit: float) -> bool:
    """Whether a quantity of material in this unit is a number of the lot's
    pieces, one blank for each. Metres, kilograms and packs are not."""
    return counts_whole_units(unit) and quantity_eq(items_per_unit, 1.0)


def capped_to_in_house(
    lot: ProductionLot,
    supply: MaterialSupply,
    quantity: float,
    unit: str,
    items_per_unit: float,
) -> float:
    """`quantity` of material, cut down to what a MIXED first position makes
    in house. Any other supply leaves it as it is, so a lot made in house
    keeps demanding what it always did, and so does a quantity that does not
    count pieces."""
    position = first_position(lot)
    if (
        supply != MaterialSupply.SHARED
        or position is None
        or not counts_pieces(unit, items_per_unit)
    ):
        return quantity
    need = in_house_need(supply, position.quantity, position_supplier_share(position))
    return min(quantity, need)


@dataclass(frozen=True, kw_only=True)
class LotMaterial:
    """One not canceled raw material demand of a lot: how much it asked for,
    how much of it arrived, from a delivery or from stock, and whether
    somebody ended it before all of it arrived."""

    demand_id: int
    quantity: float
    unit: str
    items_per_unit: float
    arrived: float
    ended_by_hand: bool

    @property
    def counted_in_pieces(self) -> bool:
        return counts_pieces(self.unit, self.items_per_unit)


@dataclass(frozen=True, kw_only=True)
class MaterialCover:
    """What the material that arrived for a lot is enough for, in pieces of
    its first position: the pieces made in house that need our material, how
    many of them are covered, and what the supplier of a shared position
    received or delivered."""

    needed: float
    covered: float
    supplier: float
    # The supplier's share is made from the supplier's own material.
    supplier_brings_own: bool

    @property
    def available(self) -> float:
        """The pieces position 1 can process in total, the supplier's share
        included, which lot_rules.open_input compares with everything the
        position processed."""
        return self.covered + (self.supplier if self.supplier_brings_own else 0.0)

    @property
    def ready(self) -> bool:
        """Whether everything made in house has its material."""
        return not quantity_gt(self.needed, self.covered)


def covered_pieces(
    needed: float, materials: Iterable[LotMaterial], *, vouched: int | None
) -> float:
    """How many of the `needed` pieces the demands cover, each the rest the
    ones before it left. `vouched` is the demand a user marked fulfilled."""
    covered = 0.0
    for material in materials:
        rest = max(needed - covered, 0.0)
        if material.demand_id == vouched:
            covered += rest
        elif material.counted_in_pieces:
            covered += min(material.arrived, rest)
        elif quantity_gt(material.quantity, 0.0):
            covered += min(material.arrived / material.quantity, 1.0) * rest
    return covered


def removed_in_house(position: LotPosition) -> float:
    """The pieces the position's own orders processed and did not accept.
    The position shrank by them, and they used up material."""
    return sum((o.pieces_processed - o.pieces_accepted for o in position.production_orders), 0.0)


def pieces_from_our_material(position: LotPosition, supply: MaterialSupply) -> float:
    """The pieces position 1 processes from our material in total, the ones
    it rejected or scrapped included. When all of the material is ours, that
    includes the pieces the supplier lost: the position shrank by them, and
    they used up material too."""
    in_house = in_house_need(supply, position.quantity, position_supplier_share(position))
    lost = position.lines_lost_quantity if supply == MaterialSupply.OURS else 0.0
    return in_house + removed_in_house(position) + lost


def material_cover(
    lot: ProductionLot, materials: Sequence[LotMaterial], *, enabled: bool
) -> MaterialCover:
    """The cover of the lot's first position by its not canceled demands.
    `enabled` is the setting that a supplier brings the material of a first
    position. The demand the lot links comes last: the others ended before
    it was created for what they left open. Only a user ends a linked demand
    of a live lot by hand, because a source switch and a supplier who takes
    the position over unlink the one they end."""
    supply = lot_supply(lot, enabled=enabled)
    position = first_position(lot)
    if position is None:
        return MaterialCover(needed=0.0, covered=0.0, supplier=0.0, supplier_brings_own=False)
    linked = lot.input_demand_id
    ordered = sorted(materials, key=lambda m: (m.demand_id == linked, m.demand_id))
    vouched = next(
        (m.demand_id for m in ordered if m.demand_id == linked and m.ended_by_hand), None
    )
    needed = pieces_from_our_material(position, supply)
    delivered = (position.order_item_quantity_delivered or 0.0) + position.closed_lines_delivered
    return MaterialCover(
        needed=needed,
        covered=covered_pieces(
            needed, ordered, vouched=None if lot.status in TERMINAL_LOT_STATUSES else vouched
        ),
        supplier=max(delivered, position.provisioned_quantity),
        supplier_brings_own=supply == MaterialSupply.SHARED,
    )
