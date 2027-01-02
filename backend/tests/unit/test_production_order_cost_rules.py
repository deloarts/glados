"""
What a completed production order cost
(domain/services/production_order_cost_rules.py): machine and labour by kind
of work, the persons and unattended share its steps plan, and the split of a
total nobody assessed.
"""

from dataclasses import replace
from datetime import UTC
from datetime import datetime

import pytest

from src.modules.fulfillment.domain.entities.learned_estimate_sample import LearnedEstimateSample
from src.modules.fulfillment.domain.entities.learned_estimate_sample import SampleEstimates
from src.modules.fulfillment.domain.entities.lot_step import LotStep
from src.modules.fulfillment.domain.entities.production_order_cost import CostTerms
from src.modules.fulfillment.domain.entities.production_order_cost import WorkMinutes
from src.modules.fulfillment.domain.services.production_order_cost_rules import cost_parts
from src.modules.fulfillment.domain.services.production_order_cost_rules import persons_for
from src.modules.fulfillment.domain.services.production_order_cost_rules import (
    planned_unattended_share,
)
from src.modules.fulfillment.domain.services.production_order_cost_rules import work_minutes
from src.modules.fulfillment.domain.value_objects.learning import SampleSource

DAY = datetime(2026, 3, 2, 8, 0, tzinfo=UTC)
TERMS = CostTerms(
    machine_rate_id=1,
    machine_hourly=4200,
    labour_rate_id=2,
    labour_hourly=5000,
    tending_load=50.0,
    persons=1.0,
)


def _step(per_piece: float | None, persons: int = 1, unattended: float | None = None) -> LotStep:
    return LotStep(
        id=1,
        created=DAY,
        note=None,
        estimated_setup_minutes=None,
        estimated_minutes_per_piece=per_piece,
        sequence=1,
        creator_id=1,
        fabrication_method_id=12,
        lot_id=1,
        position_id=1,
        source_process_id=None,
        unattended_share=unattended,
        method_persons_required=persons,
    )


def _sample(source: SampleSource) -> LearnedEstimateSample:
    assessed = source == SampleSource.ASSESSMENT
    return LearnedEstimateSample(
        id=1,
        production_order_id=1,
        production_order_number="PO-1",
        project_id=None,
        made_item_id=None,
        part_number=None,
        revision="",
        method_keys=("f12",),
        is_inspection=False,
        expected_complexity=None,
        assessed_complexity=None,
        source=source,
        actual_setup_minutes=20.0 if assessed else None,
        actual_attended_minutes=60.0 if assessed else None,
        actual_unattended_minutes=40.0 if assessed else None,
        actual_total_minutes=120.0,
        pieces=10.0,
        quantity=10.0,
        estimates=SampleEstimates(),
        completed_at=DAY,
        created=DAY,
    )


def test_setup_binds_everyone_attended_work_by_the_tending_load_and_unattended_nobody() -> None:
    minutes = WorkMinutes(setup=30, attended=60, unattended=120, split_estimated=False)

    parts = cost_parts(minutes, replace(TERMS, persons=2.0))

    assert (parts.machine_setup, parts.machine_attended, parts.machine_unattended) == (
        2100,
        4200,
        8400,
    )
    assert (parts.labour_setup, parts.labour_attended) == (5000, 5000)
    assert (parts.machine, parts.labour, parts.total) == (14700, 10000, 24700)


def test_work_without_a_machine_costs_labour_only() -> None:
    terms = replace(TERMS, machine_rate_id=None, machine_hourly=0, tending_load=100.0)

    parts = cost_parts(WorkMinutes(0, 30, 0, split_estimated=True), terms)

    assert (parts.machine, parts.labour) == (0, 2500)


def test_an_assessment_gives_the_split_and_a_bare_total_follows_the_planned_share() -> None:
    assert work_minutes(_sample(SampleSource.ASSESSMENT), 75.0) == WorkMinutes(
        setup=20.0, attended=60.0, unattended=40.0, split_estimated=False
    )
    assert work_minutes(_sample(SampleSource.INTERVALS), 75.0) == WorkMinutes(
        setup=0.0, attended=30.0, unattended=90.0, split_estimated=True
    )


def test_steps_count_by_their_estimate_or_evenly_when_one_has_none() -> None:
    long, short = _step(9.0, persons=1, unattended=80.0), _step(1.0, persons=2)

    assert persons_for([long, short]) == pytest.approx(1.1)
    assert planned_unattended_share([long, short], 10.0) == pytest.approx(73.0)
    assert persons_for([long, _step(None, persons=2)]) == pytest.approx(1.5)
    assert (persons_for([]), planned_unattended_share([], 10.0)) == (1.0, 10.0)
