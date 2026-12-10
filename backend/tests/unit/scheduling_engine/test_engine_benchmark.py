"""
Wall-clock guard for the constructive engine with people: a shop of about
the size the plan expects open at once, a thousand orders on twenty
machines in lots of three positions with a crew of four per method on a
working week, is dated well under a second, and ten times that within the
engine's default time budget. The shop is built without randomness, so a
regression reproduces exactly. Marked `benchmark`, so the regular unit run
leaves it out.
"""

import time
from dataclasses import replace

import pytest

from src.modules.fulfillment.domain.entities.admin_settings.planning import (
    DEFAULT_ENGINE_TIME_BUDGET_SECONDS,
)
from src.modules.fulfillment.domain.services.crew_capacity import CrewDefinition
from src.modules.fulfillment.domain.services.crew_capacity import PersonCapacity
from src.modules.fulfillment.domain.services.scheduling import PredecessorPosition
from src.modules.fulfillment.domain.services.scheduling import build_machine_calendar
from src.modules.fulfillment.domain.services.scheduling.engine import EngineSnapshot
from src.modules.fulfillment.domain.services.scheduling.engine import repair_schedule_with_people
from src.modules.fulfillment.domain.services.scheduling.engine import validate_schedule
from src.modules.fulfillment.domain.services.scheduling.engine.planning import EnginePlanning
from src.modules.fulfillment.domain.services.scheduling.engine.planning import MachinePlanningRow
from src.modules.fulfillment.domain.services.scheduling.engine.planning import OrderPlanning
from src.modules.fulfillment.domain.services.scheduling.engine.planning import StepTimes
from src.modules.fulfillment.domain.value_objects.lot_status import LotPositionKind
from src.modules.fulfillment.domain.value_objects.work_interval import WorkInterval
from tests.unit.scheduling_engine._instances import NOW
from tests.unit.scheduling_engine._instances import WEEK
from tests.unit.scheduling_service._helpers import make_context

METHODS = 5
EARLY = {day: (WorkInterval(5 * 60, 480),) for day in range(5)}
LATE = {day: (WorkInterval(13 * 60, 480),) for day in range(5)}
EVENING = {day: (WorkInterval(21 * 60, 300),) for day in range(5)}


def _shop(machines: int, lots_per_machine: int) -> EngineSnapshot:
    """Lots of three positions, each on the next machine in turn, each
    order of one step of the machine's method."""
    calendar = build_machine_calendar(WEEK, None, {})
    queues: dict[int, list] = {m: [] for m in range(1, machines + 1)}
    orders: dict[int, OrderPlanning] = {}
    order_id = 0
    for lot in range(machines * lots_per_machine):
        earlier: list[PredecessorPosition] = []
        for sequence in (1, 2, 3):
            order_id += 1
            machine = (lot + sequence) % machines + 1
            position_id = lot * 3 + sequence
            ctx = replace(
                make_context(
                    order_id=order_id,
                    queue_sequence=lot,
                    position_sequence=sequence,
                    estimated_duration_minutes=60 + (order_id % 7) * 15,
                ),
                lot_id=lot + 1,
                lot_position_id=position_id,
                predecessor_positions=tuple(earlier),
            )
            queues[machine].append(ctx)
            minutes = ctx.estimated_duration_minutes
            orders[order_id] = OrderPlanning(
                2, (StepTimes(machine % METHODS + 1, None, 15, minutes - 15, None, 1),)
            )
            earlier.append(
                PredecessorPosition(
                    position_id=position_id,
                    sequence=sequence,
                    kind=LotPositionKind.INTERNAL.value,
                    external_ready_at=None,
                    stored_internal_ready_at=None,
                )
            )
    early = build_machine_calendar(EARLY, None, {})
    late = build_machine_calendar(LATE, None, {})
    people = tuple(
        PersonCapacity(user_id, 1, early if user_id % 2 else late, None, 70.0)
        for user_id in range(1, METHODS * 4 + 1)
    )
    crews = tuple(
        CrewDefinition(
            method,
            frozenset(range((method - 1) * 4 + 1, method * 4 + 1)),
            frozenset({method}),
            frozenset(),
        )
        for method in range(1, METHODS + 1)
    )
    return EngineSnapshot(
        machine_queues=queues,
        machine_calendars={m: calendar for m in queues},
        pool_queues={},
        pool_members={},
        manual_queue=[],
        manual_calendar=calendar,
        unassigned=[],
        now=NOW,
        planning=EnginePlanning(
            orders=orders,
            machines={m: MachinePlanningRow(100.0, 30.0, 90.0, EVENING) for m in queues},
            crews=crews,
            people=people,
            absences={},
        ),
    )


def _timed(snapshot: EngineSnapshot) -> float:
    started = time.perf_counter()
    run = repair_schedule_with_people(snapshot)
    elapsed = time.perf_counter() - started
    assert validate_schedule(snapshot, run.result, run.people) == []
    print(f"\nengine with people: {elapsed * 1000:.0f} ms for {len(snapshot.contexts())} orders")
    return elapsed


@pytest.mark.benchmark
def test_a_thousand_orders_with_people_take_well_under_a_second() -> None:
    assert _timed(_shop(machines=20, lots_per_machine=17)) < 1.0


@pytest.mark.benchmark
def test_ten_thousand_orders_with_people_stay_within_the_time_budget() -> None:
    assert _timed(_shop(machines=50, lots_per_machine=67)) < DEFAULT_ENGINE_TIME_BUDGET_SECONDS
