"""
Builds the learning sample of a completed production order. No I/O.

The actual time comes from the operator's assessment when the order has
one: setup as assessed, processing as minutes per piece times the pieces
processed, split into attended and unattended by the assessed unattended
share. Without one it is the booked work time (booked_work.py), clipped to
the working time the caller passes, and for manual work shared evenly with
the operator's other manual orders running at the same moment; that gives a
total only.

The estimates are those in force now, which is the final completion when the
sync runs soon after it: the PDM estimate of the made item's processes, the
lot steps' own estimate where a planner changed it away from PDM, the share
of the project's time budget, and the order's duration where a planner typed
one. Inspection steps without any estimate are left out, as the estimate
source of an order leaves them out.
"""

from collections.abc import Iterable
from collections.abc import Mapping
from collections.abc import Sequence
from dataclasses import dataclass
from dataclasses import replace
from datetime import datetime
from itertools import pairwise

from src.modules.catalogue.domain.value_objects.step_role import StepRole
from src.modules.fulfillment.domain.entities.learned_estimate_sample import LearnedEstimateSample
from src.modules.fulfillment.domain.entities.learned_estimate_sample import SampleEstimates
from src.modules.fulfillment.domain.entities.learned_estimate_sample import method_key
from src.modules.fulfillment.domain.entities.lot_step import LotStep
from src.modules.fulfillment.domain.entities.production_order import ProductionOrder
from src.modules.fulfillment.domain.policies.booked_work import BookedOrder
from src.modules.fulfillment.domain.policies.booked_work import Window
from src.modules.fulfillment.domain.policies.booked_work import WorkSpan
from src.modules.fulfillment.domain.policies.booked_work import clip_to_windows
from src.modules.fulfillment.domain.policies.booked_work import derive_work_spans
from src.modules.fulfillment.domain.services.production_order_rules import (
    compute_estimated_duration_minutes,
)
from src.modules.fulfillment.domain.value_objects.interruption_ended_by import InterruptionEndedBy
from src.modules.fulfillment.domain.value_objects.learning import SampleExclusion
from src.modules.fulfillment.domain.value_objects.learning import SampleSource
from src.modules.fulfillment.domain.value_objects.production_status import ComplexityClass
from src.shared_kernel.domain.services.clock import as_utc

# Two estimates closer than this are the same one, so an untouched lot step
# does not count as a Glados estimate next to its PDM one.
_SAME_MINUTES = 1e-6


@dataclass(frozen=True)
class ProcessEstimate:
    """The PDM estimate of one made item process."""

    setup_minutes: int | None
    minutes_per_piece: float | None


@dataclass(frozen=True)
class SampleInput:
    order: ProductionOrder
    steps: Sequence[LotStep]
    processes: Mapping[int, ProcessEstimate]
    expected_complexity: ComplexityClass | None
    # The working time the booked spans are clipped to: the machine's
    # working and unattended hours, or for manual work the default calendar,
    # replaced by the operator's default shift where `operator_windows` has
    # one.
    windows: Sequence[Window]
    operator_windows: Mapping[int, Sequence[Window]]
    # The booked spans of the operator's other manual orders, for sharing;
    # empty for an order on a machine.
    other_manual_spans: Sequence[WorkSpan]
    completed_at: datetime
    now: datetime


def booked_order(order: ProductionOrder) -> BookedOrder:
    return BookedOrder(
        actual_start=order.actual_start,
        actual_end=order.actual_end,
        canceled_at=order.canceled_at,
        quantity=order.quantity,
        first_started_operator_id=order.first_started_operator_id,
        interruptions=order.interruptions,
        completions=order.completions,
    )


def counted_steps(steps: Sequence[LotStep]) -> list[LotStep]:
    """The steps an estimate is made of: every fabrication step, and an
    inspection step only when it carries an estimate."""
    return [
        s
        for s in steps
        if s.role != StepRole.INSPECTION
        or s.estimated_minutes_per_piece is not None
        or s.time_budget_per_piece is not None
    ]


def step_estimates(
    steps: Sequence[LotStep], processes: Mapping[int, ProcessEstimate]
) -> SampleEstimates:
    """The estimates a position's steps carry: PDM, Glados where it differs
    from PDM, and the budget share."""
    counted = counted_steps(steps)
    pdm = _pdm(counted, processes)
    glados = _glados(counted)
    if pdm is not None and glados is not None and _same(pdm, glados):
        glados = None
    return SampleEstimates(
        pdm_setup_minutes=pdm[0] if pdm else None,
        pdm_minutes_per_piece=pdm[1] if pdm else None,
        glados_setup_minutes=glados[0] if glados else None,
        glados_minutes_per_piece=glados[1] if glados else None,
        budget_minutes_per_piece=_budget(counted),
    )


def sample_estimates(
    order: ProductionOrder, steps: Sequence[LotStep], processes: Mapping[int, ProcessEstimate]
) -> SampleEstimates:
    """The step estimates, and the order's duration where a planner typed
    one that differs from what the steps compute."""
    computed = compute_estimated_duration_minutes(list(steps), order.quantity)
    planner = (
        float(order.estimated_duration_minutes)
        if order.estimated_duration_minutes != computed
        else None
    )
    return replace(step_estimates(steps, processes), planner_minutes=planner)


def _pdm(
    steps: Sequence[LotStep], processes: Mapping[int, ProcessEstimate]
) -> tuple[float, float] | None:
    """Setup and per piece from the made item's processes, None unless
    every counted step has a process with a per-piece estimate."""
    found = [processes.get(s.source_process_id) for s in steps if s.source_process_id is not None]
    if not steps or len(found) != len(steps):
        return None
    if any(p is None or p.minutes_per_piece is None for p in found):
        return None
    return (
        float(sum(p.setup_minutes or 0 for p in found if p is not None)),
        float(sum(p.minutes_per_piece or 0.0 for p in found if p is not None)),
    )


def _glados(steps: Sequence[LotStep]) -> tuple[float, float] | None:
    if not steps or any(s.estimated_minutes_per_piece is None for s in steps):
        return None
    return (
        float(sum(s.estimated_setup_minutes or 0 for s in steps)),
        float(sum(s.estimated_minutes_per_piece or 0.0 for s in steps)),
    )


def _budget(steps: Sequence[LotStep]) -> float | None:
    if not steps or any(s.time_budget_per_piece is None for s in steps):
        return None
    return float(sum(s.time_budget_per_piece or 0.0 for s in steps))


def _same(a: tuple[float, float], b: tuple[float, float]) -> bool:
    return abs(a[0] - b[0]) < _SAME_MINUTES and abs(a[1] - b[1]) < _SAME_MINUTES


def shared_minutes(spans: Sequence[WorkSpan], others: Sequence[WorkSpan]) -> float:
    """The minutes of `spans`, each moment divided by the number of the same
    operator's spans running then, these included. A span without an
    operator shares with nobody."""
    total = 0.0
    for span in spans:
        mine = [
            o for o in others if span.operator_id is not None and o.operator_id == span.operator_id
        ]
        points = sorted(
            {span.start, span.end}
            | {p for o in mine for p in (o.start, o.end) if span.start < p < span.end}
        )
        for start, end in pairwise(points):
            middle = start + (end - start) / 2
            running = 1 + sum(1 for o in mine if o.start <= middle < o.end)
            total += (end - start).total_seconds() / 60 / running
    return total


def booked_minutes(data: SampleInput) -> float:
    spans = derive_work_spans(booked_order(data.order), data.completed_at)
    if data.order.machine_id is not None:
        return sum(span.minutes for span in clip_to_windows(spans, data.windows).inside)
    inside: list[WorkSpan] = []
    for span in spans:
        windows = (
            data.operator_windows.get(span.operator_id, data.windows)
            if span.operator_id is not None
            else data.windows
        )
        inside.extend(clip_to_windows([span], windows).inside)
    return shared_minutes(inside, data.other_manual_spans)


def merge_windows(windows: Iterable[Window]) -> list[Window]:
    """The union of overlapping windows, so working and unattended hours
    that touch are not counted twice."""
    merged: list[Window] = []
    for start, end in sorted(windows):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def build_sample(data: SampleInput) -> LearnedEstimateSample:
    order = data.order
    pieces = order.pieces_processed
    assessment = (
        order.assessment if order.assessment and not order.assessment.superseded_at else None
    )
    if assessment is not None:
        processing = assessment.actual_minutes_per_piece * pieces
        unattended = processing * (assessment.actual_unattended_share or 0.0) / 100
        setup = (
            float(assessment.actual_setup_minutes)
            if assessment.actual_setup_minutes is not None
            else None
        )
        source = SampleSource.ASSESSMENT
        attended: float | None = processing - unattended
        unattended_minutes: float | None = unattended
        total = processing + (setup or 0.0)
    else:
        source = SampleSource.INTERVALS
        setup = attended = unattended_minutes = None
        total = booked_minutes(data)
    return LearnedEstimateSample(
        id=0,
        production_order_id=order.id,
        production_order_number=order.production_order_number,
        project_id=order.project_id,
        made_item_id=order.made_item_id or None,
        part_number=order.made_item_part_number or None,
        revision=order.made_item_revision,
        method_keys=tuple(
            method_key(s.fabrication_method_id, s.inspection_method_id) for s in data.steps
        ),
        is_inspection=bool(data.steps) and all(s.role == StepRole.INSPECTION for s in data.steps),
        expected_complexity=data.expected_complexity,
        assessed_complexity=assessment.complexity if assessment else None,
        source=source,
        actual_setup_minutes=setup,
        actual_attended_minutes=attended,
        actual_unattended_minutes=unattended_minutes,
        actual_total_minutes=total,
        pieces=pieces,
        quantity=order.quantity,
        estimates=sample_estimates(order, data.steps, data.processes),
        completed_at=as_utc(data.completed_at),
        created=as_utc(data.now),
        exclusion=_exclusion(order, pieces, total),
    )


def _exclusion(order: ProductionOrder, pieces: float, total: float) -> SampleExclusion | None:
    if any(i.ended_by == InterruptionEndedBy.CUT for i in order.interruptions):
        return SampleExclusion.CUT
    if pieces <= 0:
        return SampleExclusion.NO_PIECES
    if total <= 0:
        return SampleExclusion.NO_TIME
    return None
