"""The people terms of a schedule's score, for either scheduler.

The engine's record of its own run says what its phases drew and waited
for. The walk draws nothing, so its windows are accounted the way the
engine accounts the windows it keeps: each order's phases are laid over its
window, in the draw order of the ready queue, and what the people on shift
cannot give is overload. Both schedulers' figures are counted alike, so the
comparison shows where the walk dates more work than the people can do.
"""

from dataclasses import dataclass
from datetime import UTC
from datetime import date
from datetime import datetime

from src.modules.fulfillment.domain.services.scheduling.engine.people import PeopleRecord
from src.modules.fulfillment.domain.services.scheduling.engine.people_run import PeopleRun
from src.modules.fulfillment.domain.services.scheduling.engine.planning import priority_rank
from src.modules.fulfillment.domain.services.scheduling.engine.repair import keeps_its_dates
from src.modules.fulfillment.domain.services.scheduling.engine.snapshot import EngineSnapshot
from src.modules.fulfillment.domain.services.scheduling.forward_walk import ScheduleWalkResult
from src.modules.fulfillment.domain.services.scheduling.walk_context import ScheduledOrder
from src.shared_kernel.domain.services.clock import as_utc

_LATEST = datetime.max.replace(tzinfo=UTC)


@dataclass(frozen=True)
class PeopleScore:
    # Minutes the windows need beyond what the people on shift have.
    people_overload_minutes: int
    # The orders whose windows need such minutes.
    people_overloaded_orders: int
    # The orders a phase of which waited for people.
    people_waiting_orders: int
    # The orders left undated because no qualified person had minutes.
    no_crew_hours_orders: int


def has_people(snapshot: EngineSnapshot) -> bool:
    """Whether the snapshot holds any crew to draw from."""
    return snapshot.planning is not None and bool(snapshot.planning.crews)


def score_people(record: PeopleRecord) -> PeopleScore:
    overloaded = [o for o in record.orders.values() if o.overload_minutes > 0.5]
    return PeopleScore(
        people_overload_minutes=round(sum(o.overload_minutes for o in record.orders.values())),
        people_overloaded_orders=len(overloaded),
        people_waiting_orders=sum(1 for o in record.orders.values() if o.waited),
        no_crew_hours_orders=len(record.no_crew_hours),
    )


def account_schedule(snapshot: EngineSnapshot, result: ScheduleWalkResult) -> PeopleRecord:
    """The people record of a schedule that drew nobody: every dated window
    accounted in the ready queue's order, kept windows first, then by
    start, priority, target date and order id."""
    planning = snapshot.planning
    if planning is None:
        return PeopleRecord({}, frozenset())
    run = PeopleRun(planning, snapshot.machine_calendars, snapshot.manual_calendar, snapshot.now)
    contexts = {ctx.order_id: ctx for ctx in snapshot.contexts()}
    dated: list[tuple[ScheduledOrder, int | None]] = []
    for machine_id, orders in result.by_machine.items():
        dated.extend((s, machine_id) for s in orders)
    for orders in result.by_pool.values():
        dated.extend((s, s.trial_machine_id) for s in orders if s.trial_machine_id is not None)
    dated.extend((s, None) for s in result.manual)

    def key(item: tuple[ScheduledOrder, int | None]) -> tuple[int, datetime, int, date, int]:
        scheduled = item[0]
        ctx = contexts[scheduled.order_id]
        start = as_utc(scheduled.planned_start) if scheduled.planned_start else _LATEST
        return (
            0 if keeps_its_dates(ctx) else 1,
            start,
            priority_rank(planning, ctx.order_id),
            ctx.target_date or date.max,
            ctx.order_id,
        )

    for scheduled, placed_on in sorted(dated, key=key):
        ctx = contexts.get(scheduled.order_id)
        if ctx is None or (placed_on is not None and placed_on not in snapshot.machine_calendars):
            continue
        run.account(
            ctx,
            placed_on,
            scheduled.planned_start,
            scheduled.planned_end,
            kept=keeps_its_dates(ctx),
        )
    return run.record()
