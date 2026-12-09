"""What the constructive engine reads beyond the walk's queues: per order its
priority and the times of its steps, the machines' planning rows, the crews,
the people with their shifts and the absences.

The walk reads none of this, so the shadow run still dates one snapshot with
both schedulers. The repair mode orders its ready queue by the priority; the
other parts are what the engine needs once people's minutes are drawn.

A step's times are whole minutes, scaled so that an order's steps add up to
the duration stored on the order. The stored duration is what the walk
places, so an engine that places the steps one after another still covers
exactly the walk's minutes, also where a step's estimate changed after the
order was built.
"""

from collections.abc import Mapping
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from math import floor

from src.modules.fulfillment.domain.services.crew_capacity import CrewDefinition
from src.modules.fulfillment.domain.services.crew_capacity import PersonCapacity
from src.modules.fulfillment.domain.value_objects.production_status import UrgencyClass
from src.modules.fulfillment.domain.value_objects.work_interval import WorkInterval

# Lower ranks go first in the ready queue.
PRIORITY_RANK: Mapping[str, int] = {
    UrgencyClass.CRITICAL.value: 0,
    UrgencyClass.HIGH.value: 1,
    UrgencyClass.NORMAL.value: 2,
    UrgencyClass.LOW.value: 3,
}
DEFAULT_PRIORITY_RANK = PRIORITY_RANK[UrgencyClass.NORMAL.value]


@dataclass(frozen=True)
class StepTimes:
    """One step of an order in whole minutes. The unattended share is the
    step's own; None means the share of the machine the order runs on,
    which for a pool order is known only once it is placed."""

    fabrication_method_id: int | None
    inspection_method_id: int | None
    setup_minutes: int
    processing_minutes: int
    unattended_share: float | None
    persons_required: int


@dataclass(frozen=True)
class OrderPlanning:
    priority_rank: int
    steps: tuple[StepTimes, ...]


@dataclass(frozen=True)
class MachinePlanningRow:
    """A machine's planning row; every share is a percentage."""

    tending_load: float
    default_unattended_share: float
    plannable_share: float
    unattended_weekly_hours: Mapping[int, tuple[WorkInterval, ...]]


@dataclass(frozen=True)
class EnginePlanning:
    """Every order and machine of the snapshot has an entry. The crews, the
    people and the absences are empty while no crew exists."""

    orders: Mapping[int, OrderPlanning]
    machines: Mapping[int, MachinePlanningRow]
    crews: tuple[CrewDefinition, ...]
    people: tuple[PersonCapacity, ...]
    absences: Mapping[tuple[int, date], int | None]


@dataclass(frozen=True)
class RawStepTimes:
    """A step's times as the estimates give them, before scaling."""

    fabrication_method_id: int | None
    inspection_method_id: int | None
    setup_minutes: float
    processing_minutes: float
    unattended_share: float | None
    persons_required: int


def priority_rank(planning: EnginePlanning | None, order_id: int) -> int:
    """The order's rank in the ready queue; normal without planning inputs."""
    if planning is None or order_id not in planning.orders:
        return DEFAULT_PRIORITY_RANK
    return planning.orders[order_id].priority_rank


def scaled_step_times(steps: Sequence[RawStepTimes], stored_minutes: int) -> tuple[StepTimes, ...]:
    """The steps in whole minutes that add up to `stored_minutes`. Each
    setup and processing part is scaled by the same factor and rounded by
    the largest remainder, ties to the earlier part, so the result never
    depends on anything but its input. Steps whose estimates add up to
    nothing get the stored minutes as processing of the first step."""
    if not steps:
        return ()
    parts = [value for step in steps for value in (step.setup_minutes, step.processing_minutes)]
    total = sum(parts)
    if total <= 0:
        minutes = [0] * len(parts)
        minutes[1] = max(0, stored_minutes)
    else:
        minutes = _largest_remainder(
            [value * max(0, stored_minutes) / total for value in parts], max(0, stored_minutes)
        )
    return tuple(
        StepTimes(
            fabrication_method_id=step.fabrication_method_id,
            inspection_method_id=step.inspection_method_id,
            setup_minutes=minutes[2 * index],
            processing_minutes=minutes[2 * index + 1],
            unattended_share=step.unattended_share,
            persons_required=step.persons_required,
        )
        for index, step in enumerate(steps)
    )


def _largest_remainder(shares: Sequence[float], whole: int) -> list[int]:
    floors = [floor(share) for share in shares]
    left = whole - sum(floors)
    by_remainder = sorted(range(len(shares)), key=lambda i: (floors[i] - shares[i], i))
    for index in by_remainder[:left]:
        floors[index] += 1
    return floors
