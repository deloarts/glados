"""
When the raw material of a lot's first step counts as there for the promise
(application/services/promise_material.py): rework and arrived material are
ready, ordered lines that all carry a date count from the latest, and
anything else is assumed to arrive after the default material lead time.
"""

from dataclasses import replace
from datetime import date
from types import SimpleNamespace
from typing import Any
from typing import cast
from zoneinfo import ZoneInfo

from src.modules.fulfillment.application.services.promise_material import resolve_material_readiness
from src.modules.fulfillment.application.services.scheduling_context import SchedulingRepos
from src.modules.fulfillment.domain.entities.source_item_allocation import (
    SourceItemDemandAllocation,
)
from src.modules.fulfillment.domain.services.promise import MATERIAL_READY
from src.modules.fulfillment.domain.services.promise import MaterialReadiness
from src.modules.fulfillment.domain.value_objects.promise_status import MaterialReadinessKind
from tests.unit._lot_materials import LinkedDemandMaterials
from tests.unit.test_promise_forecast import _lot
from tests.unit.test_promise_forecast import _position

ZONE = ZoneInfo("Europe/Vienna")
TODAY = date(2026, 3, 2)
ASSUMED = MaterialReadiness(MaterialReadinessKind.ASSUMED, date(2026, 3, 12))


class _Repo:
    def __init__(self, **answers: Any) -> None:
        self._answers = answers

    def __getattr__(self, name: str) -> Any:
        async def call(*_args: object, **_kwargs: object) -> Any:
            return self._answers[name]

        return call


class _Lots(LinkedDemandMaterials):
    def __init__(self, arrived: float) -> None:
        self._arrived = arrived

    async def get_raw_material_arrived_quantities(self, demand_ids: list[int]) -> dict[int, float]:
        return dict.fromkeys(demand_ids, self._arrived)


def _repos(arrived: float = 0.0, lines: list[tuple[date | None, date | None]] = ()) -> Any:
    allocations = [
        SourceItemDemandAllocation(demand_item_id=7, order_item_id=100 + i, quantity=10.0)
        for i in range(len(lines))
    ]
    order_items = [
        SimpleNamespace(id=100 + i, delivery_date=delivered, expected_delivery_date=expected)
        for i, (delivered, expected) in enumerate(lines)
    ]
    return cast(
        SchedulingRepos,
        SimpleNamespace(
            source_item_demands=_Repo(get_by_ids=[SimpleNamespace(id=7)]),
            lots=_Lots(arrived),
            source_item_allocations=_Repo(get_by_demand_item_ids=allocations),
            order_items=_Repo(get_by_ids=order_items),
        ),
    )


async def _readiness(repos: Any, **lot_values: Any) -> MaterialReadiness:
    lot = replace(_lot([_position(1)]), **{"input_demand_id": 7, **lot_values})
    result = await resolve_material_readiness([lot], repos, 10, zone=ZONE, today=TODAY)
    return result[lot.id]


async def test_a_rework_lot_needs_no_material() -> None:
    assert await _readiness(_repos(), source_made_item_id=3) == MATERIAL_READY


async def test_arrived_material_that_covers_the_first_step_is_ready() -> None:
    assert await _readiness(_repos(arrived=10.0)) == MATERIAL_READY


async def test_lines_that_all_carry_a_date_count_from_the_latest() -> None:
    readiness = await _readiness(_repos(lines=[(None, date(2026, 3, 5)), (None, date(2026, 3, 9))]))
    assert readiness == MaterialReadiness(MaterialReadinessKind.DATED, date(2026, 3, 9))


async def test_a_line_without_a_date_makes_the_date_assumed() -> None:
    assert await _readiness(_repos(lines=[(None, date(2026, 3, 5)), (None, None)])) == ASSUMED


async def test_material_not_ordered_is_assumed() -> None:
    assert await _readiness(_repos()) == ASSUMED


async def test_a_lot_without_a_demand_is_assumed() -> None:
    assert await _readiness(_repos(), input_demand_id=None) == ASSUMED
