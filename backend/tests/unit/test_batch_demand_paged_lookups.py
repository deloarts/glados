"""
The import looks part numbers and manufacturers up through a substring search,
so a short value can match more rows than one page holds. The repositories
here cut their answer into pages of two, as the real ones do at their limit.
"""

from src.modules.fulfillment.application.use_cases.bought_item_demand.batch_demand_items import (
    ValidateBatchDemandRows,
)
from src.modules.fulfillment.application.use_cases.made_item_demand.batch_demand_items import (
    ValidateBatchMadeItemDemandRows,
)
from src.modules.platform.domain.value_objects.permission import Permission
from tests.factories import make_user
from tests.unit import test_batch_demand_items as bought
from tests.unit import test_batch_made_item_demand_items as made

ACTOR = make_user(permissions={Permission.WRITE_DEMAND_ITEMS})


class Paged:
    """Serves the rows two at a time. With `shifting`, a row created between
    two pages pushes the last row of a page onto the next one."""

    def __init__(self, rows, *, shifting: bool = False):
        self._rows = rows
        self._shift = 1 if shifting else 0

    async def get_multi(self, filters):
        skip = filters.skip or 0
        start = skip - self._shift if skip else 0
        return len(self._rows) + self._shift, self._rows[start : start + 2]


def _bought(items, suppliers=()) -> ValidateBatchDemandRows:
    return ValidateBatchDemandRows(
        item_repo=items,
        project_repo=bought.FakeProjectRepo([bought.make_project()]),
        supplier_repo=Paged(list(suppliers)),
    )


def _made(items) -> ValidateBatchMadeItemDemandRows:
    return ValidateBatchMadeItemDemandRows(
        item_repo=items, project_repo=made.FakeProjectRepo([made.make_project()])
    )


async def _status(use_case, row) -> str:
    return (await use_case.execute(ACTOR, [row])).results[0].row_status


def _bought_numbers(*numbers: str):
    return [bought.make_item(id=n, part_number=value) for n, value in enumerate(numbers, 1)]


def _made_numbers(*numbers: str):
    return [made.make_item(id=n, part_number=value) for n, value in enumerate(numbers, 1)]


async def test_short_part_numbers_are_found_among_many_that_contain_them() -> None:
    numbers = ("17", "27", "37", "47", "7")

    row = bought.make_row(part_number="7")
    assert await _status(_bought(Paged(_bought_numbers(*numbers))), row) == "matched"
    made_row = made.make_row(part_number="7")
    assert await _status(_made(Paged(_made_numbers(*numbers))), made_row) == "matched"


async def test_a_short_manufacturer_name_is_found_among_many_that_contain_it() -> None:
    names = ("ABB One", "ABB Two", "ABB Three", "ABB")
    suppliers = [bought.make_supplier(id=n, name=name) for n, name in enumerate(names, 1)]
    items = Paged([bought.make_item(manufacturer_id=4)])

    row = bought.make_row(manufacturer_name="ABB", order_code="ORD-1")
    assert await _status(_bought(items, suppliers), row) == "matched"


async def test_two_items_with_the_same_number_on_two_pages_stay_ambiguous() -> None:
    numbers = ("7", "17", "27", "7")

    row = bought.make_row(part_number="7")
    assert await _status(_bought(Paged(_bought_numbers(*numbers))), row) == "ambiguous"
    made_row = made.make_row(part_number="7")
    assert await _status(_made(Paged(_made_numbers(*numbers))), made_row) == "ambiguous"


async def test_one_item_read_on_two_pages_is_not_ambiguous() -> None:
    numbers = ("17", "7", "27")

    row = bought.make_row(part_number="7")
    items = Paged(_bought_numbers(*numbers), shifting=True)
    assert await _status(_bought(items), row) == "matched"
    made_row = made.make_row(part_number="7")
    made_items = Paged(_made_numbers(*numbers), shifting=True)
    assert await _status(_made(made_items), made_row) == "matched"
