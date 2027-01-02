"""
Computes what a production order cost from its actual minutes and the rates
in force on the day it was completed, and what an open one is expected to
cost from its planned minutes. No I/O.

Setup binds every person the work needs. Attended processing binds them by
the machine's tending load, and unattended processing binds nobody. The
machine is charged for all three. Work without a machine has no machine cost
and binds its people fully.
"""

from collections.abc import Callable
from collections.abc import Sequence
from datetime import datetime

from src.modules.fulfillment.domain.entities.cost_rate import CostRate
from src.modules.fulfillment.domain.entities.learned_estimate_sample import LearnedEstimateSample
from src.modules.fulfillment.domain.entities.lot_step import LotStep
from src.modules.fulfillment.domain.entities.machine_planning import MachinePlanning
from src.modules.fulfillment.domain.entities.production_order_cost import CostParts
from src.modules.fulfillment.domain.entities.production_order_cost import CostTerms
from src.modules.fulfillment.domain.entities.production_order_cost import ProductionOrderCost
from src.modules.fulfillment.domain.entities.production_order_cost import WorkMinutes
from src.modules.fulfillment.domain.services.learning_samples import counted_steps
from src.modules.fulfillment.domain.value_objects.learning import SampleSource
from src.shared_kernel.domain.services.clock import as_utc

FULL_TENDING_LOAD = 100.0


def _weighted(steps: Sequence[LotStep], value: Callable[[LotStep], float]) -> float:
    """The mean over the steps, weighted by their estimated minutes per
    piece, or evenly as soon as one of them has no estimate."""
    minutes = [s.estimated_minutes_per_piece for s in steps]
    weights = [float(m) for m in minutes if m is not None]
    if len(weights) != len(steps) or sum(weights) <= 0:
        weights = [1.0] * len(steps)
    pairs = zip(steps, weights, strict=True)
    return sum(value(s) * weight for s, weight in pairs) / sum(weights)


def persons_for(steps: Sequence[LotStep]) -> float:
    """The people the work needs at once; one without any step."""
    counted = counted_steps(steps) or steps
    return _weighted(counted, lambda s: float(s.method_persons_required)) if counted else 1.0


def planned_unattended_share(steps: Sequence[LotStep], machine_default: float) -> float:
    """Percent of the processing planned to run without people."""
    counted = counted_steps(steps) or steps
    if not counted:
        return machine_default
    return _weighted(
        counted,
        lambda s: s.unattended_share if s.unattended_share is not None else machine_default,
    )


def work_minutes(sample: LearnedEstimateSample, unattended_share: float) -> WorkMinutes:
    """The sample's minutes by kind. Only an assessment knows them, so
    without one the total is split by `unattended_share`."""
    if sample.source == SampleSource.ASSESSMENT:
        return WorkMinutes(
            setup=sample.actual_setup_minutes or 0.0,
            attended=sample.actual_attended_minutes or 0.0,
            unattended=sample.actual_unattended_minutes or 0.0,
            split_estimated=False,
        )
    unattended = sample.actual_total_minutes * unattended_share / 100
    return WorkMinutes(
        setup=0.0,
        attended=sample.actual_total_minutes - unattended,
        unattended=unattended,
        split_estimated=True,
    )


def planned_minutes(duration: float, setup: float, unattended_share: float) -> WorkMinutes:
    """The planned duration by kind: its setup, and the rest split by
    `unattended_share`."""
    setup = min(setup, duration)
    unattended = (duration - setup) * unattended_share / 100
    return WorkMinutes(
        setup=setup,
        attended=duration - setup - unattended,
        unattended=unattended,
        split_estimated=True,
    )


def build_terms(
    machine_rate: CostRate | None,
    labour_rate: CostRate,
    machine: MachinePlanning | None,
    steps: Sequence[LotStep],
) -> CostTerms:
    """The terms of an order on `machine`, or of work without one."""
    return CostTerms(
        machine_rate_id=machine_rate.id if machine_rate else None,
        machine_hourly=machine_rate.amount if machine_rate else 0,
        labour_rate_id=labour_rate.id,
        labour_hourly=labour_rate.amount,
        tending_load=machine.tending_load if machine else FULL_TENDING_LOAD,
        persons=persons_for(steps),
    )


def cost_parts(minutes: WorkMinutes, terms: CostTerms) -> CostParts:
    machine = terms.machine_hourly / 60
    labour = terms.labour_hourly / 60 * terms.persons
    return CostParts(
        machine_setup=round(minutes.setup * machine),
        machine_attended=round(minutes.attended * machine),
        machine_unattended=round(minutes.unattended * machine),
        labour_setup=round(minutes.setup * labour),
        labour_attended=round(minutes.attended * labour * terms.tending_load / 100),
    )


def build_cost(
    sample: LearnedEstimateSample,
    machine_id: int | None,
    terms: CostTerms,
    unattended_share: float,
    now: datetime,
) -> ProductionOrderCost:
    minutes = work_minutes(sample, unattended_share)
    return ProductionOrderCost(
        id=0,
        production_order_id=sample.production_order_id,
        production_order_number=sample.production_order_number,
        sample_id=sample.id,
        project_id=sample.project_id,
        made_item_id=sample.made_item_id,
        machine_id=machine_id,
        terms=terms,
        minutes=minutes,
        parts=cost_parts(minutes, terms),
        completed_at=as_utc(sample.completed_at),
        created=as_utc(now),
    )
