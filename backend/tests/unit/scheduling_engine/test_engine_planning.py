"""
The engine's planning inputs (domain/services/scheduling/engine/planning.py)
and the snapshot's stored format: a step's times are whole minutes that add
up to the order's stored duration; the planning part reads back from the
stored form unchanged and is covered by the hash; and a stored format 1
document, written before the format had a number, still reads back and
dates as before.
"""

from dataclasses import replace
from datetime import UTC
from datetime import date
from pathlib import Path

import pytest

from src.modules.fulfillment.domain.services.crew_capacity import CrewDefinition
from src.modules.fulfillment.domain.services.crew_capacity import PersonCapacity
from src.modules.fulfillment.domain.services.scheduling import PredecessorPosition
from src.modules.fulfillment.domain.services.scheduling import build_machine_calendar
from src.modules.fulfillment.domain.services.scheduling.engine import EngineSnapshot
from src.modules.fulfillment.domain.services.scheduling.engine import repair_schedule
from src.modules.fulfillment.domain.services.scheduling.engine import snapshot_from_json
from src.modules.fulfillment.domain.services.scheduling.engine import snapshot_hash
from src.modules.fulfillment.domain.services.scheduling.engine import snapshot_to_json
from src.modules.fulfillment.domain.services.scheduling.engine.planning import EnginePlanning
from src.modules.fulfillment.domain.services.scheduling.engine.planning import MachinePlanningRow
from src.modules.fulfillment.domain.services.scheduling.engine.planning import OrderPlanning
from src.modules.fulfillment.domain.services.scheduling.engine.planning import RawStepTimes
from src.modules.fulfillment.domain.services.scheduling.engine.planning import scaled_step_times
from src.modules.fulfillment.domain.value_objects.lot_status import LotPositionKind
from src.modules.fulfillment.domain.value_objects.work_interval import WorkInterval
from tests.unit.scheduling_engine._instances import NOW
from tests.unit.scheduling_engine._instances import WEEK
from tests.unit.scheduling_engine._instances import placements
from tests.unit.scheduling_engine._instances import walk
from tests.unit.scheduling_service._helpers import make_context

_FORMAT_1 = Path(__file__).parent / "fixtures" / "snapshot_format_1.json"


def _raw(setup: float, processing: float, unattended: float | None = None) -> RawStepTimes:
    return RawStepTimes(
        fabrication_method_id=3,
        inspection_method_id=None,
        setup_minutes=setup,
        processing_minutes=processing,
        unattended_share=unattended,
        persons_required=1,
    )


def test_step_times_add_up_to_the_stored_duration() -> None:
    steps = scaled_step_times([_raw(25.5, 40.25), _raw(10, 14.25)], 90)

    assert sum(s.setup_minutes + s.processing_minutes for s in steps) == 90
    assert [(s.setup_minutes, s.processing_minutes) for s in steps] == [(26, 40), (10, 14)]


def test_step_times_follow_a_stored_duration_that_differs_from_the_estimates() -> None:
    steps = scaled_step_times([_raw(30, 30), _raw(0, 60, unattended=50.0)], 60)

    assert [(s.setup_minutes, s.processing_minutes) for s in steps] == [(15, 15), (0, 30)]
    assert steps[1].unattended_share == 50.0


def test_steps_without_estimates_carry_the_stored_duration_as_processing() -> None:
    steps = scaled_step_times([_raw(0, 0), _raw(0, 0)], 45)

    assert [(s.setup_minutes, s.processing_minutes) for s in steps] == [(0, 45), (0, 0)]
    assert scaled_step_times([], 45) == ()


def _snapshot(planning: EnginePlanning | None) -> EngineSnapshot:
    first = replace(make_context(order_id=1, queue_sequence=1), lot_id=1, lot_position_id=10)
    second = replace(
        make_context(order_id=2, queue_sequence=1, position_sequence=2),
        lot_id=1,
        lot_position_id=20,
        predecessor_positions=(
            PredecessorPosition(
                position_id=10,
                sequence=1,
                kind=LotPositionKind.INTERNAL.value,
                external_ready_at=None,
                stored_internal_ready_at=None,
            ),
        ),
    )
    calendar = build_machine_calendar(WEEK, None, {}, zone=UTC)
    return EngineSnapshot(
        machine_queues={1: [first], 2: [second]},
        machine_calendars={1: calendar, 2: calendar},
        pool_queues={},
        pool_members={},
        manual_queue=[],
        manual_calendar=calendar,
        unassigned=[],
        now=NOW,
        planning=planning,
    )


def _planning() -> EnginePlanning:
    shift = build_machine_calendar({0: 480, 1: 480, 2: 480, 3: 480, 4: 360}, None, {}, zone=UTC)
    return EnginePlanning(
        orders={
            1: OrderPlanning(priority_rank=0, steps=scaled_step_times([_raw(20, 40)], 60)),
            2: OrderPlanning(priority_rank=2, steps=scaled_step_times([_raw(0, 60, 25.0)], 60)),
        },
        machines={
            1: MachinePlanningRow(100.0, 0.0, 90.0, {day: () for day in range(7)}),
            2: MachinePlanningRow(50.0, 20.0, 85.0, {0: (WorkInterval(1020, 600),)}),
        },
        crews=(CrewDefinition(5, frozenset({11, 12}), frozenset({3}), frozenset()),),
        people=(
            PersonCapacity(12, None, None, None, 70.0),
            PersonCapacity(11, 1, shift, 420, 70.0),
        ),
        absences={(11, date(2026, 7, 29)): None, (12, date(2026, 7, 28)): 120},
    )


def test_the_planning_part_reads_back_from_its_stored_form() -> None:
    snapshot = _snapshot(_planning())
    document = snapshot_to_json(snapshot)

    again = snapshot_from_json(document)

    assert again.planning is not None
    assert snapshot_to_json(again) == document
    assert again.planning.orders == snapshot.planning.orders  # type: ignore[union-attr]
    assert again.planning.machines == snapshot.planning.machines  # type: ignore[union-attr]
    assert again.planning.absences == snapshot.planning.absences  # type: ignore[union-attr]
    assert [p.user_id for p in again.planning.people] == [11, 12]
    assert again.planning.people[0].shift_calendar == _planning().people[1].shift_calendar


def test_the_hash_covers_the_planning_part() -> None:
    planning = _planning()
    other = replace(planning, absences={})

    assert snapshot_hash(snapshot_to_json(_snapshot(planning))) != snapshot_hash(
        snapshot_to_json(_snapshot(other))
    )
    assert snapshot_hash(snapshot_to_json(_snapshot(None))) != snapshot_hash(
        snapshot_to_json(_snapshot(planning))
    )


def test_the_planning_part_changes_no_date_while_people_are_off() -> None:
    with_planning, without = _snapshot(_planning()), _snapshot(None)

    assert placements(repair_schedule(with_planning)) == placements(repair_schedule(without))
    assert placements(repair_schedule(with_planning)) == placements(walk(without))


def test_a_stored_format_1_document_reads_back_and_dates_as_before() -> None:
    """The fixture was written in format 1, which had no format number and
    no planning part, from a synthetic two-order chain."""
    document = _FORMAT_1.read_bytes()

    snapshot = snapshot_from_json(document)

    assert snapshot.planning is None
    assert placements(repair_schedule(snapshot)) == placements(walk(snapshot))
    assert placements(repair_schedule(snapshot)) == placements(repair_schedule(_snapshot(None)))


def test_an_unknown_format_is_refused() -> None:
    document = snapshot_to_json(_snapshot(None)).replace(b'"format":2', b'"format":3')

    with pytest.raises(ValueError, match="format 3"):
        snapshot_from_json(document)
