"""
Sums up what a lot cost: its raw material, its external work, and the frozen
machine and labour costs of its production orders. No I/O.

A purchased part costs its share of the order line that bought it, price and
extra costs. Nothing here is stored, because a price on an order line does
not change unless somebody corrects that line, and material from stock is
priced as of the day it was taken. An amount nobody knows is a part without
an amount, never a zero.
"""

from collections.abc import Iterable
from collections.abc import Sequence
from dataclasses import dataclass

from src.modules.fulfillment.domain.entities.order_extra_cost import OrderExtraCost
from src.modules.fulfillment.domain.entities.order_item import OrderItem
from src.modules.fulfillment.domain.entities.production_order_cost import ProductionOrderCost
from src.modules.fulfillment.domain.services.extra_cost_rules import signed_amount
from src.modules.fulfillment.domain.value_objects.lot_cost import LotPurchaseBasis
from src.modules.fulfillment.domain.value_objects.lot_cost import LotPurchaseKind
from src.modules.fulfillment.domain.value_objects.order_status import OrderItemStatus

PLACED_LINE_STATUSES = frozenset(
    {
        OrderItemStatus.ORDERED,
        OrderItemStatus.PARTIALLY_DELIVERED,
        OrderItemStatus.DELIVERED,
    }
)


@dataclass(frozen=True, kw_only=True)
class LotPurchase:
    """One purchased part of a lot's cost."""

    kind: LotPurchaseKind
    basis: LotPurchaseBasis
    name: str
    quantity: float
    unit: str
    amount: int | None  # net cents, None when nobody knows it
    order_id: int | None = None
    order_item_id: int | None = None


@dataclass(frozen=True, kw_only=True)
class LotCost:
    """Net cents. The sums hold what is known, and `missing` and
    `uncosted_orders` count what is not."""

    lot_id: int
    lot_number: str
    purchases: tuple[LotPurchase, ...]
    material: int
    external_work: int
    machine: int
    labour: int
    missing: int  # purchased parts without an amount
    uncosted_orders: int  # completed production orders without a cost yet
    # True when a part of the sums rests on a last price or a split of the
    # working time nobody assessed.
    estimated: bool
    good_pieces: float

    @property
    def total(self) -> int:
        return self.material + self.external_work + self.machine + self.labour

    @property
    def per_piece(self) -> int | None:
        """The total over the good pieces, so scrap raises it. None while
        there is none."""
        return round(self.total / self.good_pieces) if self.good_pieces > 0 else None


def extra_cost_shares(
    lines: Iterable[OrderItem], costs: Iterable[OrderExtraCost]
) -> dict[int, float]:
    """The signed extra costs each line of one order carries, by line id. A
    cost that names a line belongs to it. The others are spread over the
    lines that are not canceled, by their value, or evenly while none of
    them has one."""
    live = [line for line in lines if line.status != OrderItemStatus.CANCELED]
    shares = {line.id: 0.0 for line in live}
    whole_order = 0
    for cost in costs:
        amount = signed_amount(cost.kind, cost.amount)
        if cost.order_item_id is None:
            whole_order += amount
        elif cost.order_item_id in shares:
            shares[cost.order_item_id] += amount
    values = {line.id: (line.price or 0) * line.quantity for line in live}
    total = sum(values.values())
    for line in live:
        part = values[line.id] / total if total > 0 else 1 / len(live)
        shares[line.id] += whole_order * part
    return shares


def line_purchase(
    kind: LotPurchaseKind, line: OrderItem, quantity: float, extra_costs: float
) -> LotPurchase:
    """The cost of `quantity` units of a line with its share of the line's
    extra costs."""
    share = quantity / line.quantity if line.quantity > 0 else 0.0
    return LotPurchase(
        kind=kind,
        basis=LotPurchaseBasis.NO_PRICE if line.price is None else LotPurchaseBasis.ORDER,
        name=line.item_article_name or line.item_specification,
        quantity=quantity,
        unit=line.unit,
        amount=None if line.price is None else round(line.price * quantity + extra_costs * share),
        order_id=line.order_id,
        order_item_id=line.id,
    )


def stock_purchase(
    name: str,
    quantity: float,
    unit: str,
    items_per_unit: float,
    last: OrderItem | None,
    kind: LotPurchaseKind = LotPurchaseKind.MATERIAL,
) -> LotPurchase:
    """Something at the price of `last`, the line that bought the same
    before, such as material from stock. A line in another unit cannot be
    converted, so it counts as none."""
    amount: int | None = None
    if last is not None and last.price is not None and last.unit == unit:
        per_item = last.price / (last.items_per_unit or 1)
        amount = round(per_item * (items_per_unit or 1) * quantity)
    return LotPurchase(
        kind=kind,
        basis=LotPurchaseBasis.NO_PURCHASE if amount is None else LotPurchaseBasis.LAST_PRICE,
        name=name,
        quantity=quantity,
        unit=unit,
        amount=amount,
    )


def sum_lot_cost(
    lot_id: int,
    lot_number: str,
    purchases: Sequence[LotPurchase],
    order_costs: Sequence[ProductionOrderCost],
    uncosted_orders: int,
    good_pieces: float,
) -> LotCost:
    def known(kind: LotPurchaseKind) -> int:
        return sum(p.amount or 0 for p in purchases if p.kind == kind)

    return LotCost(
        lot_id=lot_id,
        lot_number=lot_number,
        purchases=tuple(purchases),
        material=known(LotPurchaseKind.MATERIAL),
        external_work=known(LotPurchaseKind.EXTERNAL_WORK),
        machine=sum(c.parts.machine for c in order_costs),
        labour=sum(c.parts.labour for c in order_costs),
        missing=sum(1 for p in purchases if p.amount is None),
        uncosted_orders=uncosted_orders,
        estimated=any(p.basis == LotPurchaseBasis.LAST_PRICE for p in purchases)
        or any(c.minutes.split_estimated for c in order_costs),
        good_pieces=good_pieces,
    )
