"""
Takes the money out of order and quote request results whose reader may not
see costs. Like the lifecycle actions, it runs on results after a use case,
for reads and mutation responses alike. `costs_hidden` tells the client that
a price was withheld, as opposed to never entered.
"""

from collections.abc import Iterable

from src.modules.fulfillment.application.dto.order_dto import OrderItemResult
from src.modules.fulfillment.application.dto.order_dto import OrderResult
from src.modules.fulfillment.application.dto.quote_request_dto import QuoteRequestResult
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.services.cost_permission_rules import can_read_costs


def withhold_line_costs(lines: Iterable[OrderItemResult], reader: User) -> None:
    if can_read_costs(reader):
        return
    for line in lines:
        line.price = None
        line.costs_hidden = True


def withhold_order_costs(orders: Iterable[OrderResult], reader: User) -> None:
    if can_read_costs(reader):
        return
    for order in orders:
        withhold_line_costs(order.items, reader)
        order.extra_costs = []
        order.lines_total = None
        order.extra_costs_total = 0
        order.net_total = None
        order.costs_hidden = True


def without_hidden_costs(request: QuoteRequestResult, reader: User) -> QuoteRequestResult:
    """`request` as `reader` may see it. Which offer is the cheapest is
    withheld as well, since it ranks the prices."""
    if can_read_costs(reader):
        return request
    request.costs_hidden = True
    request.cheapest_complete_supplier_id = None
    for line in request.lines:
        line.awarded_price = None
        line.cheapest_supplier_id = None
    for row in request.suppliers:
        for quote in row.quotes:
            quote.unit_price = None
        row.extra_costs = []
        row.lines_total = 0
        row.extra_costs_total = 0
        row.total = 0
    return request
