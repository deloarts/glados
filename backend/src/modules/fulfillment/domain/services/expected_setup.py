"""The expected setup of a production order.

There is no changeover matrix: a planner or the floor enters the setup they
expect for a run, given the order before it on its machine, and the actual
setup comes from the manufacturing assessment. The expected setup takes the
place of the estimated setup of the order's steps in the duration the
scheduler plans with; the stored estimate stays as it is. The order before
it is recorded with it, so the order is flagged once another order stands
there, since the changeover it was assessed for no longer happens.
"""

from collections.abc import Iterable

from src.modules.fulfillment.domain.entities.lot_step import LotStep
from src.modules.fulfillment.domain.entities.production_order import ProductionOrder


def previous_order_ids(queue: Iterable[ProductionOrder]) -> dict[int, int | None]:
    """The order directly before each order of one machine's live queue, by
    queue place, None for the first."""
    ordered = sorted(queue, key=lambda o: (o.queue_sequence, o.id))
    return {
        order.id: ordered[index - 1].id if index > 0 else None
        for index, order in enumerate(ordered)
    }


def assessed_for_other_predecessor(order: ProductionOrder, previous_id: int | None) -> bool:
    """Whether another order now stands before the order than the one its
    expected setup was entered for. With nothing before it the changeover
    still comes from the order it was assessed for, which ran meanwhile."""
    return (
        order.expected_setup_minutes is not None
        and previous_id is not None
        and previous_id != order.expected_setup_predecessor_order_id
    )


def planning_duration_minutes(order: ProductionOrder, steps: Iterable[LotStep]) -> int:
    """The order's estimated duration with its expected setup in place of
    the estimated setup of its steps, never less than the setup itself."""
    if order.expected_setup_minutes is None:
        return order.estimated_duration_minutes
    estimated_setup = sum(step.estimated_setup_minutes or 0 for step in steps)
    return max(
        order.expected_setup_minutes,
        order.estimated_duration_minutes - estimated_setup + order.expected_setup_minutes,
    )
