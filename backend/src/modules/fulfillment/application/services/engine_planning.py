"""
The constructive engine's planning inputs (engine/planning.py), built from
what a run already read for the walk: per order its lot's priority and its
steps' times, the machines' planning rows, and through the crew load's
reader the crews, the people with their shifts and the absences. The people
are read exactly as the board's crew load reads them, so the two count a
person's minutes alike.
"""

from collections.abc import Iterable
from collections.abc import Mapping
from dataclasses import replace
from datetime import date
from datetime import timedelta

from src.modules.fulfillment.application.services.crew_load_service import CrewLoadReader
from src.modules.fulfillment.application.services.crew_load_service import crew_definition
from src.modules.fulfillment.application.services.crew_load_service import order_steps
from src.modules.fulfillment.application.services.crew_load_service import people_capacities
from src.modules.fulfillment.domain.entities.lot_step import LotStep
from src.modules.fulfillment.domain.entities.machine_planning import MachinePlanning
from src.modules.fulfillment.domain.entities.production_lot import ProductionLot
from src.modules.fulfillment.domain.entities.production_order import ProductionOrder
from src.modules.fulfillment.domain.services.production_order_rules import (
    resolve_effective_per_piece_minutes,
)
from src.modules.fulfillment.domain.services.scheduling import OrderSchedulingContext
from src.modules.fulfillment.domain.services.scheduling.engine.planning import DEFAULT_PRIORITY_RANK
from src.modules.fulfillment.domain.services.scheduling.engine.planning import PRIORITY_RANK
from src.modules.fulfillment.domain.services.scheduling.engine.planning import EnginePlanning
from src.modules.fulfillment.domain.services.scheduling.engine.planning import MachinePlanningRow
from src.modules.fulfillment.domain.services.scheduling.engine.planning import OrderPlanning
from src.modules.fulfillment.domain.services.scheduling.engine.planning import RawStepTimes
from src.modules.fulfillment.domain.services.scheduling.engine.planning import scaled_step_times
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import MachineCalendar
from src.modules.fulfillment.domain.value_objects.work_interval import day_intervals

# How far ahead the absences are read: well past where a phase may still
# look for people's minutes.
PEOPLE_DAYS = 120


async def load_engine_planning(
    crew_load: CrewLoadReader,
    *,
    contexts: Iterable[OrderSchedulingContext],
    orders_by_id: Mapping[int, ProductionOrder],
    lots_by_id: Mapping[int, ProductionLot | None],
    plant: MachineCalendar,
    machine_ids: list[int],
    today: date,
) -> EnginePlanning:
    """The planning inputs of every order and machine of one snapshot. The
    crews, people and absences stay empty while no crew exists."""
    sources = await crew_load.load(machine_ids, today, today + timedelta(days=PEOPLE_DAYS), today)
    machines = (
        sources.machines if sources is not None else await crew_load.load_machines(machine_ids)
    )
    return EnginePlanning(
        orders={
            ctx.order_id: _order(ctx, orders_by_id.get(ctx.order_id), lots_by_id)
            for ctx in contexts
        },
        machines={
            machine_id: _machine(
                machines.get(machine_id) or MachinePlanning.default_for(machine_id)
            )
            for machine_id in machine_ids
        },
        crews=tuple(crew_definition(crew) for crew in sources.crews) if sources else (),
        people=tuple(people_capacities(sources, plant)) if sources else (),
        absences={(a.user_id, a.absence_date): a.minutes for a in sources.absences}
        if sources
        else {},
    )


def _order(
    ctx: OrderSchedulingContext,
    order: ProductionOrder | None,
    lots_by_id: Mapping[int, ProductionLot | None],
) -> OrderPlanning:
    if order is None:
        return OrderPlanning(DEFAULT_PRIORITY_RANK, ())
    steps = [_raw(step, order.quantity) for step in order_steps(order, lots_by_id)]
    if order.expected_setup_minutes is not None and steps:
        # The expected setup is the run's whole setup, paid before its first step.
        steps = [
            replace(step, setup_minutes=float(order.expected_setup_minutes) if index == 0 else 0.0)
            for index, step in enumerate(steps)
        ]
    return OrderPlanning(
        priority_rank=PRIORITY_RANK.get(order.priority.value, DEFAULT_PRIORITY_RANK),
        steps=scaled_step_times(steps, ctx.estimated_duration_minutes),
    )


def _raw(step: LotStep, quantity: float) -> RawStepTimes:
    per_piece, _source = resolve_effective_per_piece_minutes(step)
    return RawStepTimes(
        fabrication_method_id=step.fabrication_method_id,
        inspection_method_id=step.inspection_method_id,
        setup_minutes=float(step.estimated_setup_minutes or 0),
        processing_minutes=quantity * per_piece,
        unattended_share=step.unattended_share,
        persons_required=step.method_persons_required,
    )


def _machine(planning: MachinePlanning) -> MachinePlanningRow:
    return MachinePlanningRow(
        tending_load=planning.tending_load,
        default_unattended_share=planning.default_unattended_share,
        plannable_share=planning.plannable_share,
        unattended_weekly_hours={
            day: day_intervals(planning.unattended_weekly_hours.get(day, ())) for day in range(7)
        },
    )
