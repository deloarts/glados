"""
Sums up what a made item cost over its lots, and what its engineering cost.
No I/O.

The average counts finished lots only, scrapped ones included, since a
running lot has not spent all it will. Engineering is spent once for the
item, so it stays apart from the cost per piece, and its share falls with
every piece made.
"""

from collections.abc import Iterable
from collections.abc import Sequence
from dataclasses import dataclass

from src.modules.fulfillment.domain.entities.engineering_time import EngineeringTime
from src.modules.fulfillment.domain.services.lot_cost_rules import LotCost


@dataclass(frozen=True, kw_only=True)
class FinishedLotsCost:
    """Net cents over all finished lots. The sums hold what is known, and
    `missing` and `uncosted_orders` count what is not."""

    lots: int
    good_pieces: float
    material: int
    external_work: int
    machine: int
    labour: int
    missing: int
    uncosted_orders: int
    estimated: bool

    @property
    def total(self) -> int:
        return self.material + self.external_work + self.machine + self.labour

    @property
    def per_piece(self) -> int | None:
        """None while there is no good piece."""
        return round(self.total / self.good_pieces) if self.good_pieces > 0 else None


@dataclass(frozen=True, kw_only=True)
class EngineeringCost:
    minutes: int
    amount: int  # net cents of the costed entries
    uncosted_minutes: int  # time on days no engineering rate covers
    per_piece: int | None  # over all good pieces, None while there is none


def sum_finished_lots(lots: Sequence[LotCost]) -> FinishedLotsCost:
    return FinishedLotsCost(
        lots=len(lots),
        good_pieces=sum(lot.good_pieces for lot in lots),
        material=sum(lot.material for lot in lots),
        external_work=sum(lot.external_work for lot in lots),
        machine=sum(lot.machine for lot in lots),
        labour=sum(lot.labour for lot in lots),
        missing=sum(lot.missing for lot in lots),
        uncosted_orders=sum(lot.uncosted_orders for lot in lots),
        estimated=any(lot.estimated for lot in lots),
    )


def sum_engineering(entries: Iterable[EngineeringTime], good_pieces: float) -> EngineeringCost:
    held = list(entries)
    amount = sum(e.amount or 0 for e in held)
    return EngineeringCost(
        minutes=sum(e.minutes for e in held),
        amount=amount,
        uncosted_minutes=sum(e.minutes for e in held if e.amount is None),
        per_piece=round(amount / good_pieces) if good_pieces > 0 else None,
    )
