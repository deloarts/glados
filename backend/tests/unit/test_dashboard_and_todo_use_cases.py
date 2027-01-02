"""
GetDashboardSummary's spend window and day buckets in the tenant's timezone,
and GetTodoSources reading every page of its filtered lists.
"""

from datetime import UTC
from datetime import date
from datetime import datetime
from datetime import timedelta
from typing import Any
from typing import cast
from zoneinfo import ZoneInfo

from pydantic import BaseModel

from src.modules.fulfillment.application.dto.bought_item_demand_dto import DemandItemResult
from src.modules.fulfillment.application.dto.made_item_demand_dto import MadeItemDemandItemResult
from src.modules.fulfillment.application.dto.order_dto import OrderResult
from src.modules.fulfillment.application.dto.source_item_demand_dto import SourceItemDemandResult
from src.modules.fulfillment.application.use_cases.dashboard.get_dashboard_summary import (
    SPEND_WINDOW_DAYS,
)
from src.modules.fulfillment.application.use_cases.dashboard.get_dashboard_summary import (
    GetDashboardSummary,
)
from src.modules.fulfillment.application.use_cases.todo.get_todo_sources import TODO_HORIZON_DAYS
from src.modules.fulfillment.application.use_cases.todo.get_todo_sources import GetTodoSources
from src.modules.fulfillment.domain.entities.promise_status import LotPromiseStatus
from src.modules.fulfillment.domain.services.extra_cost_rules import PricedLine
from src.modules.fulfillment.domain.value_objects.promise_status import PromiseReason
from src.modules.fulfillment.domain.value_objects.promise_status import PromiseStatus
from src.modules.fulfillment.ports.outbound.repositories.order_repository import OrderSpendFacts
from src.modules.fulfillment.ports.outbound.repositories.production_lot_repository import TodoLotRow
from src.modules.platform.const import MAX_PAGE_SIZE
from src.modules.platform.domain.value_objects.permission import Permission
from tests.factories import make_user

VIENNA = ZoneInfo("Europe/Vienna")
TODAY = date(2026, 11, 4)


_BOOKKEEPER = make_user(permissions=[Permission.READ_COSTS])


class _Counts:
    def __init__(self, counts: dict[str, int]) -> None:
        self._counts = counts

    async def count_by_status(self) -> dict[str, int]:
        return self._counts


class _Orders:
    def __init__(self, facts: list[OrderSpendFacts]) -> None:
        self.facts = facts
        self.window: tuple[datetime, datetime] | None = None

    async def get_spend_facts(
        self, ordered_from: datetime, ordered_before: datetime
    ) -> list[OrderSpendFacts]:
        self.window = (ordered_from, ordered_before)
        return [f for f in self.facts if ordered_from <= f.ordered_date < ordered_before]


def _summary(orders: _Orders) -> GetDashboardSummary:
    return GetDashboardSummary(
        lot_repo=cast(Any, _Counts({"planned": 2, "draft": 1})),
        bought_demand_repo=cast(Any, _Counts({"open": 3})),
        made_demand_repo=cast(Any, _Counts({})),
        source_demand_repo=cast(Any, _Counts({"canceled": 1})),
        order_repo=cast(Any, orders),
    )


async def test_the_spend_window_is_thirty_tenant_days_ending_today() -> None:
    orders = _Orders([])

    result = await _summary(orders).execute(_BOOKKEEPER, TODAY, VIENNA)

    window_from = TODAY - timedelta(days=SPEND_WINDOW_DAYS - 1)
    # Midnight in Vienna, an hour before midnight UTC in winter.
    assert orders.window == (
        datetime(2026, 10, 5, 22, 0, tzinfo=UTC),
        datetime(2026, 11, 4, 23, 0, tzinfo=UTC),
    )
    assert result.spend.window_from == window_from
    assert result.spend.window_to == TODAY
    assert [d.day for d in result.spend.days] == [
        window_from + timedelta(days=i) for i in range(SPEND_WINDOW_DAYS)
    ]
    assert result.spend.order_count == 0
    assert result.spend.net_total == 0


async def test_an_order_counts_on_its_day_in_the_tenants_timezone() -> None:
    # 23:30 UTC on 2 November is 00:30 on 3 November in Vienna.
    late_evening = OrderSpendFacts(
        ordered_date=datetime(2026, 11, 2, 23, 30, tzinfo=UTC),
        lines=[
            PricedLine(price=1000, quantity=2.0),
            PricedLine(price=500, quantity=1.0, canceled=True),
            PricedLine(price=None, quantity=4.0),
        ],
        extra_costs=[("shipping", 300), ("discount", 100)],
    )
    unpriced = OrderSpendFacts(ordered_date=datetime(2026, 11, 3, 9, 0, tzinfo=UTC))
    orders = _Orders([late_evening, unpriced])

    result = await _summary(orders).execute(_BOOKKEEPER, TODAY, VIENNA)

    by_day = {d.day: d.net_total for d in result.spend.days}
    assert by_day[date(2026, 11, 3)] == 2000 + 300 - 100
    assert by_day[date(2026, 11, 2)] == 0
    assert result.spend.order_count == 2
    assert result.spend.net_total == 2200


async def test_the_status_counts_are_listed_by_status() -> None:
    result = await _summary(_Orders([])).execute(_BOOKKEEPER, TODAY, VIENNA)

    assert [(c.status, c.count) for c in result.lots] == [("draft", 1), ("planned", 2)]
    assert [(c.status, c.count) for c in result.bought_demands] == [("open", 3)]
    assert result.made_demands == []
    assert [(c.status, c.count) for c in result.source_demands] == [("canceled", 1)]


class _Page:
    def __init__(self, total: int, items: list[Any]) -> None:
        self.total = total
        self.items = items


def _lot_row(id: int) -> TodoLotRow:
    return TodoLotRow(
        id=id,
        lot_number=f"L-{id}",
        quantity=5.0,
        quantity_completed=0.0,
        status="draft",
        priority="normal",
        required_delivery_date=None,
        target_date=None,
        made_item_part_number="PN-1",
        made_item_article_name="Shaft",
        made_item_revision="A",
        demand_status="",
        project_number="P-1",
        source_approval_status="not_required",
    )


class _TodoLots:
    """The lots of the horizon, plus any other lot asked for by id."""

    def __init__(self, *in_horizon: int) -> None:
        self._in_horizon = in_horizon
        self.calls: list[tuple[date, list[int]]] = []

    async def get_todo_rows(self, horizon: date, also_ids: Any = ()) -> list[TodoLotRow]:
        self.calls.append((horizon, list(also_ids)))
        others = [i for i in also_ids if i not in self._in_horizon]
        return [_lot_row(i) for i in [*self._in_horizon, *others]]


def _red_promise(lot_id: int) -> LotPromiseStatus:
    walked = datetime(2026, 11, 4, 6, 0, tzinfo=UTC)
    return LotPromiseStatus(
        id=lot_id,
        lot_id=lot_id,
        status=PromiseStatus.RED,
        reason=PromiseReason.QUEUE,
        deciding_position_id=None,
        estimated=False,
        assumed=False,
        forecast_finish=None,
        target_date=TODAY,
        status_since=walked,
        pending_status=None,
        pending_since=None,
        walk_at=walked,
        computed_at=walked,
    )


class _Promises:
    def __init__(self, *red: int) -> None:
        self._red = red

    async def get_lot_ids_with_status(self, status: PromiseStatus) -> list[int]:
        return list(self._red) if status is PromiseStatus.RED else []

    async def get_lot_statuses_by_lot_ids(self, lot_ids: list[int]) -> list[Any]:
        return [_red_promise(i) for i in lot_ids if i in self._red]


class _PagedList:
    """A list use case over `total` rows of `result`, built without
    validation, that records each filter it got."""

    def __init__(self, result: type[BaseModel], total: int) -> None:
        self._rows = [result.model_construct(id=i) for i in range(total)]
        self.filters: list[Any] = []

    def _page(self, filters: Any) -> Any:
        self.filters.append(filters)
        items = self._rows[filters.skip : filters.skip + filters.limit]
        return _Page(len(self._rows), items)

    async def get_many(self, filters: Any) -> Any:
        return self._page(filters)

    async def execute(self, filters: Any) -> Any:
        return self._page(filters)


def _todo(orders: _PagedList, lots: _TodoLots, promises: _Promises | None = None) -> GetTodoSources:
    return GetTodoSources(
        orders=cast(Any, orders),
        bought_demands=cast(Any, _PagedList(DemandItemResult, 0)),
        made_demands=cast(Any, _PagedList(MadeItemDemandItemResult, 1)),
        source_demands=cast(Any, _PagedList(SourceItemDemandResult, 0)),
        lots=cast(Any, lots),
        promises=cast(Any, promises),
    )


async def test_the_todo_sources_read_every_page_with_the_horizon_filter() -> None:
    orders = _PagedList(OrderResult, MAX_PAGE_SIZE + 3)
    lots = _TodoLots(1, 2)

    result = await _todo(orders, lots).execute(TODAY, include_lots=True)

    horizon = TODAY + timedelta(days=TODO_HORIZON_DAYS)
    assert result.horizon == horizon
    assert len(result.orders) == MAX_PAGE_SIZE + 3
    assert [f.skip for f in orders.filters] == [0, MAX_PAGE_SIZE]
    assert {f.todo_horizon for f in orders.filters} == {horizon}
    assert [lot.id for lot in result.lots] == [1, 2]
    assert lots.calls == [(horizon, [])]


async def test_the_todo_sources_skip_the_lots_unless_asked() -> None:
    lots = _TodoLots(1, 2)

    result = await _todo(_PagedList(OrderResult, 0), lots).execute(TODAY, include_lots=False)

    assert result.lots == []
    assert lots.calls == []


async def test_the_todo_lots_are_the_horizon_rows_and_the_red_ones() -> None:
    lots = _TodoLots(1, 2)

    result = await _todo(_PagedList(OrderResult, 0), lots, _Promises(2, 9)).execute(
        TODAY, include_lots=True
    )

    assert [(lot.id, lot.promise is not None) for lot in result.lots] == [
        (1, False),
        (2, True),
        (9, True),
    ]
    promise = result.lots[1].promise
    assert promise is not None
    assert (promise.status, promise.frozen) == (PromiseStatus.RED, False)


async def test_the_spend_is_left_out_for_a_reader_without_read_costs() -> None:
    result = await _summary(_Orders([])).execute(make_user(permissions=[]), TODAY, VIENNA)

    assert result.spend is None
