"""
Planning inputs with people for the engine's tests: every order becomes one
step of one method, and the method's crew is either so large and so long on
shift that it never runs short, or a few people on a working week with
shares, daily maximums, absences, two-person steps, tending loads,
unattended shares and unattended hours drawn at random.
"""

from dataclasses import replace
from datetime import timedelta

from hypothesis import strategies as st

from src.modules.fulfillment.domain.services.crew_capacity import CrewDefinition
from src.modules.fulfillment.domain.services.crew_capacity import PersonCapacity
from src.modules.fulfillment.domain.services.scheduling import build_machine_calendar
from src.modules.fulfillment.domain.services.scheduling.engine import EngineSnapshot
from src.modules.fulfillment.domain.services.scheduling.engine.planning import DEFAULT_PRIORITY_RANK
from src.modules.fulfillment.domain.services.scheduling.engine.planning import EnginePlanning
from src.modules.fulfillment.domain.services.scheduling.engine.planning import MachinePlanningRow
from src.modules.fulfillment.domain.services.scheduling.engine.planning import OrderPlanning
from src.modules.fulfillment.domain.services.scheduling.engine.planning import RawStepTimes
from src.modules.fulfillment.domain.services.scheduling.engine.planning import scaled_step_times
from src.modules.fulfillment.domain.value_objects.work_interval import WorkInterval
from tests.unit.scheduling_engine._instances import MONDAY
from tests.unit.scheduling_engine._instances import WEEK

METHOD = 1
ALL_DAY = {day: (WorkInterval(0, 1440),) for day in range(7)}
EVENING = (WorkInterval(18 * 60, 240),)


def _orders(snapshot: EngineSnapshot, persons: int = 1) -> dict[int, OrderPlanning]:
    """One step per order, a quarter of it setup, adding up to its duration."""
    return {
        ctx.order_id: OrderPlanning(
            DEFAULT_PRIORITY_RANK,
            scaled_step_times(
                [
                    RawStepTimes(
                        fabrication_method_id=METHOD,
                        inspection_method_id=None,
                        setup_minutes=ctx.estimated_duration_minutes / 4,
                        processing_minutes=ctx.estimated_duration_minutes * 3 / 4,
                        unattended_share=None,
                        persons_required=persons,
                    )
                ],
                ctx.estimated_duration_minutes,
            ),
        )
        for ctx in snapshot.contexts()
    }


def neutral_machine() -> MachinePlanningRow:
    return MachinePlanningRow(100.0, 0.0, 100.0, {})


def with_ample_people(snapshot: EngineSnapshot) -> EngineSnapshot:
    """People who never run short: one more than there are orders, each on
    shift all day every day with a full share, no unattended hours and no
    margin on any machine."""
    calendar = build_machine_calendar(ALL_DAY, None, {}, zone=snapshot.manual_calendar.zone)
    members = range(1, len(snapshot.contexts()) + 2)
    planning = EnginePlanning(
        orders=_orders(snapshot),
        machines={machine_id: neutral_machine() for machine_id in snapshot.machine_calendars},
        crews=(CrewDefinition(1, frozenset(members), frozenset({METHOD}), frozenset()),),
        people=tuple(PersonCapacity(u, 1, calendar, None, 100.0) for u in members),
        absences={},
    )
    return replace(snapshot, planning=planning)


@st.composite
def with_scarce_people(draw: st.DrawFn, snapshot: EngineSnapshot) -> EngineSnapshot:
    """A few people on the working week, and everything that can make them
    short drawn at random."""
    zone = snapshot.manual_calendar.zone
    week = build_machine_calendar(WEEK, None, {}, zone=zone)
    count = draw(st.integers(1, 3))
    people = tuple(
        PersonCapacity(
            user_id,
            1,
            week,
            draw(st.sampled_from([None, None, 240])),
            float(draw(st.sampled_from([100, 70, 50]))),
        )
        for user_id in range(1, count + 1)
    )
    absences = {
        (user_id, MONDAY + timedelta(days=day)): draw(st.sampled_from([None, 120]))
        for user_id in range(1, count + 1)
        for day in draw(st.lists(st.integers(0, 6), max_size=2, unique=True))
    }
    orders = _orders(snapshot, persons=draw(st.sampled_from([1, 1, 2])))
    shares = st.sampled_from([None, 0.0, 50.0])
    orders = {
        order_id: replace(
            order,
            steps=tuple(replace(step, unattended_share=draw(shares)) for step in order.steps),
        )
        for order_id, order in orders.items()
    }
    machines = {
        machine_id: MachinePlanningRow(
            tending_load=float(draw(st.sampled_from([100, 50]))),
            default_unattended_share=float(draw(st.sampled_from([0, 30]))),
            plannable_share=float(draw(st.sampled_from([100, 90, 50]))),
            unattended_weekly_hours=draw(st.sampled_from([{}, {day: EVENING for day in range(5)}])),
        )
        for machine_id in snapshot.machine_calendars
    }
    planning = EnginePlanning(
        orders=orders,
        machines=machines,
        crews=(
            CrewDefinition(1, frozenset(range(1, count + 1)), frozenset({METHOD}), frozenset()),
        ),
        people=people,
        absences=absences,
    )
    return replace(snapshot, planning=planning)
