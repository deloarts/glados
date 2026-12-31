"""
The rules of a commitment. A planner commits an order's machine or pool, its
place in that queue's sequence and the tenant day it runs, so the floor works
from a fixed week; the order's times keep following the forecast. The plan
that committed an order records its machine, pool and place, and the order
keeps the plan and the day.

A commitment ends when the order is done, canceled or uncommitted. Extending
commits every open dated order that starts before the horizon ends; manual
edits amend the edited order only. A resource's commitment is stale once its
newest commit is a set number of working days old, and it has run out when
no committed order on it reaches today.
"""

from collections.abc import Iterable
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from datetime import datetime
from datetime import timedelta
from datetime import tzinfo

from src.modules.fulfillment.domain.entities.production_order import ProductionOrder
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import MachineCalendar
from src.modules.fulfillment.domain.value_objects.production_status import (
    TERMINAL_PRODUCTION_ORDER_STATUSES,
)
from src.modules.fulfillment.domain.value_objects.production_status import ProductionOrderStatus
from src.shared_kernel.domain.services.clock import as_utc

# A resource: (machine_id, machine_pool_id), both None for manual work.
Resource = tuple[int | None, int | None]


def resource_of(order: ProductionOrder) -> Resource:
    """The queue the floor sees the order on: its machine, else its pool."""
    if order.machine_id is not None:
        return (order.machine_id, None)
    return (None, order.machine_pool_id)


def day_of(moment: datetime, zone: tzinfo) -> date:
    return as_utc(moment).astimezone(zone).date()


def is_open(order: ProductionOrder) -> bool:
    return order.status not in TERMINAL_PRODUCTION_ORDER_STATUSES


def to_commit(orders: Iterable[ProductionOrder], horizon_end: datetime) -> list[ProductionOrder]:
    """The open, provisional orders of released lots whose forecast starts
    before the horizon ends. An undated order has no day to commit, and an
    unreleased lot's orders stay provisional (lot_release.py)."""
    return [
        order
        for order in orders
        if is_open(order)
        and order.lot_released
        and order.committed_plan_id is None
        and order.planned_start is not None
        and as_utc(order.planned_start) < horizon_end
    ]


def redated_days(orders: Iterable[ProductionOrder], zone: tzinfo) -> dict[int, date]:
    """The committed orders whose forecast day is not their committed day,
    with the forecast day, for "re-date, keep the sequence"."""
    return {
        order.id: day_of(order.planned_start, zone)
        for order in orders
        if is_open(order)
        and order.committed_plan_id is not None
        and order.planned_start is not None
        and day_of(order.planned_start, zone) != order.committed_day
    }


def is_committed_day_late(
    order: ProductionOrder, planned_start: datetime | None, today: date, zone: tzinfo
) -> bool:
    """Whether the committed order has not started and will not start on the
    day the floor was told: the day has passed, or the forecast is after it.
    `planned_start` is passed on its own, since the planning board dates the
    orders itself."""
    if order.status != ProductionOrderStatus.QUEUED or order.committed_plan_id is None:
        return False
    if order.committed_day is None:
        return False
    return order.committed_day < today or (
        planned_start is not None and day_of(planned_start, zone) > order.committed_day
    )


def working_days_after(start: date, end: date, calendar: MachineCalendar) -> int:
    """The working days after `start` up to and including `end`."""
    return sum(
        1
        for offset in range(1, (end - start).days + 1)
        if calendar.minutes_available_on(start + timedelta(days=offset)) > 0
    )


@dataclass(frozen=True)
class ResourceCommitment:
    """Where one resource's commitment stands: the latest committed day of
    its open orders, the day of its newest commit, whether that commit is
    stale, and how many of its open orders the next extension would commit."""

    resource: Resource
    committed_through: date | None
    last_commit: date | None
    stale: bool
    new_orders: int


def resource_commitments(
    orders: Iterable[ProductionOrder],
    last_commits: Mapping[Resource, datetime],
    horizon_end: datetime,
    today: date,
    stale_after_working_days: int,
    calendar: MachineCalendar,
    zone: tzinfo,
) -> list[ResourceCommitment]:
    """One entry per resource with open orders, in resource order. A resource
    with an order to commit is stale while it has no commit yet or once its
    newest commit is `stale_after_working_days` working days old; one with
    nothing to commit is not nagged about its age. A resource whose
    committed days all lie before today has run out, which counts as stale
    too."""
    open_orders = [order for order in orders if is_open(order)]
    new_by_resource: dict[Resource, int] = {}
    for order in to_commit(open_orders, horizon_end):
        new_by_resource[resource_of(order)] = new_by_resource.get(resource_of(order), 0) + 1
    through: dict[Resource, date] = {}
    resources: set[Resource] = set()
    for order in open_orders:
        resource = resource_of(order)
        resources.add(resource)
        if order.committed_day is not None:
            through[resource] = max(through.get(resource, order.committed_day), order.committed_day)
    entries = []
    for resource in sorted(resources, key=lambda r: (r[0] is None, r[0] or 0, r[1] or 0)):
        last = last_commits.get(resource)
        last_day = day_of(last, zone) if last is not None else None
        committed_through = through.get(resource)
        new_orders = new_by_resource.get(resource, 0)
        stale = (
            new_orders > 0
            and (
                last_day is None
                or working_days_after(last_day, today, calendar) >= stale_after_working_days
            )
        ) or (committed_through is not None and committed_through < today)
        entries.append(ResourceCommitment(resource, committed_through, last_day, stale, new_orders))
    return entries


@dataclass(frozen=True)
class CommitmentChange:
    """A committed order whose forecast a plan changes: its start before and
    after, and whether the plan moves it to another machine or pool."""

    order_id: int
    production_order_number: str
    lot_number: str
    made_item_part_number: str
    made_item_revision: str
    committed_day: date
    start_before: datetime | None
    start_after: datetime | None
    moved: bool


def commitment_changes(
    stored: Iterable[ProductionOrder],
    dated: Mapping[int, ProductionOrder],
    zone: tzinfo,
) -> tuple[list[CommitmentChange], list[CommitmentChange]]:
    """The committed orders a plan shifts and those it breaks. Only the day is
    committed, so a move within the same day on the same resource is no
    change. A commitment breaks when the plan moves the order to another
    machine or pool, or to another day than its committed one where it was
    not on that day already; an order that returns to its committed day is
    shifted."""
    shifted: list[CommitmentChange] = []
    broken: list[CommitmentChange] = []
    for before in stored:
        after = dated.get(before.id)
        if before.committed_day is None or after is None:
            continue
        moved = resource_of(before) != resource_of(after)
        start_before, start_after = before.planned_start, after.planned_start
        if not moved and start_before == start_after:
            continue
        day_before = day_of(start_before, zone) if start_before is not None else None
        day_after = day_of(start_after, zone) if start_after is not None else None
        if not moved and day_before == day_after:
            continue
        change = CommitmentChange(
            order_id=before.id,
            production_order_number=before.production_order_number,
            lot_number=before.lot_number,
            made_item_part_number=before.made_item_part_number,
            made_item_revision=before.made_item_revision,
            committed_day=before.committed_day,
            start_before=start_before,
            start_after=start_after,
            moved=moved,
        )
        breaks = moved or (day_after != before.committed_day and day_after != day_before)
        (broken if breaks else shifted).append(change)
    return shifted, broken
