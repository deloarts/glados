"""When the raw material of a lot's first step counts as there for the
promise. resolve_material_ready_at cannot tell the cases apart, since it
returns None for stock, for a lot without a demand, for an unresolvable
demand and for undated lines alike, and the latest known date when only
some lines carry one.

A rework lot, a lot whose first step is under way or done, and a lot whose
arrived or stock-covered material covers its first step count as ready.
Material ordered on lines that all carry a date counts from the latest of
them, a passed one as today, which is what resolve_input_material_ready_at
reads. Anything else, material not ordered, a line without a date, an
unresolvable demand and a lot that is not rework but has no demand, is
assumed to arrive after the default material lead time, so a promise built
on it is never silently green.
"""

from dataclasses import dataclass
from datetime import date
from datetime import timedelta
from datetime import tzinfo

from src.modules.fulfillment.application.services.scheduling_context import SchedulingRepos
from src.modules.fulfillment.domain.entities.lot_position import LotPosition
from src.modules.fulfillment.domain.entities.order_item import OrderItem
from src.modules.fulfillment.domain.entities.production_lot import ProductionLot
from src.modules.fulfillment.domain.services.lot_material_rules import MaterialCover
from src.modules.fulfillment.domain.services.promise import MATERIAL_READY
from src.modules.fulfillment.domain.services.promise import MaterialReadiness
from src.modules.fulfillment.domain.services.scheduling import resolve_input_material_ready_at
from src.modules.fulfillment.domain.value_objects.lot_status import LotPositionStatus
from src.modules.fulfillment.domain.value_objects.promise_status import MaterialReadinessKind
from src.modules.platform.domain.services.quantities import quantity_gt

_UNDER_WAY = frozenset(
    {
        LotPositionStatus.IN_PROGRESS,
        LotPositionStatus.PARTIALLY_COMPLETED,
        LotPositionStatus.COMPLETED,
        LotPositionStatus.CANCELED,
    }
)


def _first_position(lot: ProductionLot) -> LotPosition | None:
    return next((p for p in sorted(lot.positions, key=lambda p: p.sequence)), None)


def _needs_material(lot: ProductionLot) -> bool:
    if lot.is_alteration:
        return False
    first = _first_position(lot)
    if first is None or first.status in _UNDER_WAY:
        return False
    return not quantity_gt(first.quantity_completed, 0.0)


@dataclass(frozen=True)
class _Supply:
    """What the lots waiting for material read, loaded once for all of them."""

    demand_ids: frozenset[int]
    covers: dict[int, MaterialCover]
    lines_by_demand: dict[int, list[OrderItem]]


async def _load_supply(lots: list[ProductionLot], repos: SchedulingRepos) -> _Supply:
    covers = await repos.lots.get_material_covers(lots) if lots else {}
    wanted = sorted({lot.input_demand_id for lot in lots if lot.input_demand_id is not None})
    if not wanted:
        return _Supply(frozenset(), covers, {})
    demand_ids = sorted({d.id for d in await repos.source_item_demands.get_by_ids(wanted)})
    if not demand_ids:
        return _Supply(frozenset(), covers, {})
    allocations = await repos.source_item_allocations.get_by_demand_item_ids(demand_ids)
    item_ids = sorted({a.order_item_id for a in allocations if a.order_item_id is not None})
    items = (
        {oi.id: oi for oi in await repos.order_items.get_by_ids(item_ids, facts_only=True)}
        if item_ids
        else {}
    )
    lines: dict[int, list[OrderItem]] = {}
    for allocation in allocations:
        if allocation.order_item_id in items:
            lines.setdefault(allocation.demand_item_id, []).append(items[allocation.order_item_id])
    return _Supply(frozenset(demand_ids), covers, lines)


def _readiness_of(
    lot: ProductionLot, supply: _Supply, assumed: MaterialReadiness, *, zone: tzinfo, today: date
) -> MaterialReadiness:
    """The readiness of one lot that waits for its material."""
    # Nothing needed is no answer: a supplier who makes the whole position
    # brings the material, on a day nobody told us.
    cover = supply.covers[lot.id]
    if quantity_gt(cover.needed, 0.0) and cover.ready:
        return MATERIAL_READY
    demand_id = lot.input_demand_id
    if demand_id is None or demand_id not in supply.demand_ids:
        return assumed
    lines = supply.lines_by_demand.get(demand_id, [])
    if not lines or any(
        line.delivery_date is None and line.expected_delivery_date is None for line in lines
    ):
        return assumed
    day = resolve_input_material_ready_at(
        [(line.delivery_date, line.expected_delivery_date) for line in lines],
        zone=zone,
        today=today,
    )
    return MaterialReadiness(MaterialReadinessKind.DATED, day) if day is not None else assumed


async def resolve_material_readiness(
    lots: list[ProductionLot],
    repos: SchedulingRepos,
    default_material_lead_days: int,
    *,
    zone: tzinfo,
    today: date,
) -> dict[int, MaterialReadiness]:
    """The material readiness of every lot, in a fixed number of queries."""
    assumed = MaterialReadiness(
        MaterialReadinessKind.ASSUMED, today + timedelta(days=max(default_material_lead_days, 0))
    )
    waiting = [lot for lot in lots if _needs_material(lot)]
    supply = await _load_supply(waiting, repos)
    result = {lot.id: MATERIAL_READY for lot in lots}
    for lot in waiting:
        result[lot.id] = _readiness_of(lot, supply, assumed, zone=zone, today=today)
    return result
