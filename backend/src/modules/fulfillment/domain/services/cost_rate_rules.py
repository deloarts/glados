"""
Validity rules and arithmetic of the hourly cost rates. No I/O.
"""

from collections.abc import Iterable
from datetime import date

from src.modules.fulfillment.domain.entities.cost_rate import CostRate
from src.modules.fulfillment.domain.errors import InvalidCostRateError
from src.modules.fulfillment.domain.value_objects.cost_rate_kind import CostRateKind

type RateKey = tuple[CostRateKind, int | None]


class CostRateRules:
    @staticmethod
    def assert_machine_matches_kind(kind: CostRateKind, machine_id: int | None) -> None:
        if (kind == CostRateKind.MACHINE) != (machine_id is not None):
            raise InvalidCostRateError(
                "A machine rate names its machine, and a labour rate names none."
            )


def rates_on(rates: Iterable[CostRate], day: date) -> dict[RateKey, CostRate]:
    """The rate in force on `day` per machine and kind of labour: the latest
    one that has started by then."""
    found: dict[RateKey, CostRate] = {}
    for rate in rates:
        key = (rate.kind, rate.machine_id)
        if rate.valid_from <= day and (key not in found or found[key].valid_from < rate.valid_from):
            found[key] = rate
    return found


def hourly_with_staff(machine: int, labour: int, tending_load: float) -> int:
    """What an attended hour costs: the machine, and the share of one person
    it binds, in cents."""
    return machine + round(labour * tending_load / 100)
