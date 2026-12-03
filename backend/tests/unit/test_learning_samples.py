"""
The learning sample of a completed production order
(domain/services/learning_samples.py): which estimates it snapshots, the
actual time from an assessment or from the booked work, shared between an
operator's concurrent manual orders, and the exclusions.
"""

from dataclasses import replace
from datetime import UTC
from datetime import date
from datetime import datetime

from src.modules.fulfillment.domain.entities.lot_step import LotStep
from src.modules.fulfillment.domain.entities.manufacturing_assessment import ManufacturingAssessment
from src.modules.fulfillment.domain.entities.production_order import ProductionOrder
from src.modules.fulfillment.domain.entities.production_order_completion import (
    ProductionOrderCompletion,
)
from src.modules.fulfillment.domain.entities.production_order_interruption import (
    ProductionOrderInterruption,
)
from src.modules.fulfillment.domain.policies.booked_work import WorkSpan
from src.modules.fulfillment.domain.services.learning_samples import ProcessEstimate
from src.modules.fulfillment.domain.services.learning_samples import SampleInput
from src.modules.fulfillment.domain.services.learning_samples import build_sample
from src.modules.fulfillment.domain.services.learning_samples import merge_windows
from src.modules.fulfillment.domain.services.learning_samples import shared_minutes
from src.modules.fulfillment.domain.value_objects.interruption_ended_by import InterruptionEndedBy
from src.modules.fulfillment.domain.value_objects.interruption_reason import InterruptionReason
from src.modules.fulfillment.domain.value_objects.learning import SampleExclusion
from src.modules.fulfillment.domain.value_objects.learning import SampleSource
from src.modules.fulfillment.domain.value_objects.production_status import ComplexityClass
from src.modules.fulfillment.domain.value_objects.production_status import ProductionOrderStatus
from src.modules.fulfillment.domain.value_objects.production_status import UrgencyClass

START = datetime(2026, 3, 2, 8, 0, tzinfo=UTC)
END = datetime(2026, 3, 2, 10, 0, tzinfo=UTC)
DAY = [(datetime(2026, 3, 2, 7, 0, tzinfo=UTC), datetime(2026, 3, 2, 15, 0, tzinfo=UTC))]
ALEX = 7


def _step(
    setup: int | None = 10,
    per_piece: float | None = 2.0,
    process_id: int | None = 100,
    budget: float | None = None,
) -> LotStep:
    return LotStep(
        id=1,
        created=START,
        note=None,
        estimated_setup_minutes=setup,
        estimated_minutes_per_piece=per_piece,
        sequence=1,
        creator_id=1,
        fabrication_method_id=12,
        lot_id=1,
        position_id=1,
        source_process_id=process_id,
        time_budget_per_piece=budget,
    )


def _completion(pieces: float) -> ProductionOrderCompletion:
    return ProductionOrderCompletion(
        id=1,
        production_order_id=1,
        quantity=pieces,
        quantity_accepted=pieces,
        quantity_rejected=0.0,
        completion_date=date(2026, 3, 2),
        note=None,
        operator_id=ALEX,
        recorded_by_id=ALEX,
        created=END,
    )


def _order(minutes: int = 30, machine_id: int | None = 3, pieces: float = 10.0) -> ProductionOrder:
    return ProductionOrder(
        id=1,
        created=START,
        changed=None,
        changes=[],
        production_order_number="PO-1",
        status=ProductionOrderStatus.COMPLETED,
        priority=UrgencyClass.NORMAL,
        pinned=False,
        queue_sequence=1,
        quantity=10.0,
        quantity_completed=pieces,
        estimated_duration_minutes=minutes,
        note=None,
        planned_start=None,
        planned_end=None,
        not_before=None,
        actual_start=START,
        actual_end=END,
        creator_id=1,
        machine_id=machine_id,
        lot_position_id=1,
        first_started_operator_id=ALEX,
        completions=[_completion(pieces)],
        made_item_part_number="P-1",
        made_item_revision="A",
        made_item_id=5,
        project_id=9,
    )


def _input(order: ProductionOrder, steps: list[LotStep], **values: object) -> SampleInput:
    data = SampleInput(
        order=order,
        steps=steps,
        processes={100: ProcessEstimate(setup_minutes=10, minutes_per_piece=2.0)},
        expected_complexity=ComplexityClass.NORMAL,
        windows=DAY,
        operator_windows={},
        other_manual_spans=[],
        completed_at=END,
        now=END,
    )
    return replace(data, **values)  # type: ignore[arg-type]


def test_an_untouched_step_counts_as_pdm_only_and_the_typed_duration_as_planner() -> None:
    sample = build_sample(_input(_order(minutes=45), [_step()]))

    assert sample.estimates.pdm_minutes_per_piece == 2.0
    assert sample.estimates.pdm_setup_minutes == 10.0
    assert sample.estimates.glados_minutes_per_piece is None
    assert sample.estimates.planner_minutes == 45.0
    assert sample.method_keys == ("f12",)
    assert sample.part_number == "P-1"
    assert sample.project_id == 9


def test_a_changed_step_is_a_glados_estimate_and_a_computed_duration_no_planner_one() -> None:
    sample = build_sample(_input(_order(minutes=40), [_step(per_piece=3.0)]))

    assert sample.estimates.glados_minutes_per_piece == 3.0
    assert sample.estimates.pdm_minutes_per_piece == 2.0
    assert sample.estimates.planner_minutes is None


def test_a_step_without_estimate_carries_its_budget_share_and_no_pdm() -> None:
    step = _step(setup=None, per_piece=None, process_id=None, budget=1.5)

    sample = build_sample(_input(_order(minutes=15), [step]))

    assert sample.estimates.budget_minutes_per_piece == 1.5
    assert sample.estimates.pdm_minutes_per_piece is None
    assert sample.estimates.glados_minutes_per_piece is None


def test_the_assessment_gives_setup_attended_and_unattended_minutes() -> None:
    order = _order()
    order.assessment = ManufacturingAssessment(
        id=1,
        production_order_id=1,
        operator_id=ALEX,
        actual_minutes_per_piece=3.0,
        actual_setup_minutes=12,
        complexity=ComplexityClass.VERY,
        note=None,
        created=END,
        actual_unattended_share=50.0,
    )

    sample = build_sample(_input(order, [_step()]))

    assert sample.source == SampleSource.ASSESSMENT
    assert sample.actual_setup_minutes == 12.0
    assert sample.actual_attended_minutes == 15.0
    assert sample.actual_unattended_minutes == 15.0
    assert sample.actual_total_minutes == 42.0
    assert sample.assessed_complexity == ComplexityClass.VERY


def test_without_assessment_the_booked_time_inside_working_time_counts() -> None:
    windows = [(datetime(2026, 3, 2, 9, 0, tzinfo=UTC), datetime(2026, 3, 2, 15, 0, tzinfo=UTC))]

    sample = build_sample(_input(_order(), [_step()], windows=windows))

    assert sample.source == SampleSource.INTERVALS
    assert sample.actual_total_minutes == 60.0
    assert sample.actual_setup_minutes is None


def test_manual_work_is_shared_with_the_operators_other_manual_order() -> None:
    other = WorkSpan(
        datetime(2026, 3, 2, 9, 0, tzinfo=UTC), datetime(2026, 3, 2, 11, 0, tzinfo=UTC), ALEX
    )

    sample = build_sample(_input(_order(machine_id=None), [_step()], other_manual_spans=[other]))

    # 08:00 to 09:00 alone, 09:00 to 10:00 shared with the other order.
    assert sample.actual_total_minutes == 90.0


def test_manual_work_is_clipped_to_the_operators_shift() -> None:
    shift = [(datetime(2026, 3, 2, 9, 30, tzinfo=UTC), datetime(2026, 3, 2, 18, 0, tzinfo=UTC))]

    sample = build_sample(
        _input(_order(machine_id=None), [_step()], operator_windows={ALEX: shift})
    )

    assert sample.actual_total_minutes == 30.0


def test_an_order_cut_short_is_kept_but_excluded() -> None:
    order = _order()
    order.interruptions = [
        ProductionOrderInterruption(
            id=1,
            production_order_id=1,
            paused_at=END,
            resumed_at=END,
            paused_by_id=ALEX,
            resumed_by_id=ALEX,
            created=END,
            reason=InterruptionReason.MANUAL,
            ended_by=InterruptionEndedBy.CUT,
        )
    ]

    assert build_sample(_input(order, [_step()])).exclusion == SampleExclusion.CUT
    assert (
        build_sample(_input(_order(pieces=0.0), [_step()])).exclusion == SampleExclusion.NO_PIECES
    )


def test_shared_minutes_ignore_other_operators_and_merge_windows_joins_overlaps() -> None:
    mine = WorkSpan(START, END, ALEX)
    theirs = WorkSpan(START, END, ALEX + 1)

    assert shared_minutes([mine], [theirs]) == 120.0
    assert merge_windows([(START, END), (END, END.replace(hour=12)), (START, START)]) == [
        (START, END.replace(hour=12))
    ]
