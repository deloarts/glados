"""
Dating with the constructive engine instead of the forward walk. The
recompute, the schedule board and the shadow run build the engine's snapshot
from the walk's inputs, run the engine within a time budget in the worker
thread, and turn the engine's typed errors into a failure the caller keeps.

In the experimental scheduler mode the recompute and the board date with the
engine: with people while the planning setting asks for it and a crew
exists, otherwise without people, which dates every order as the walk does.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass
from dataclasses import field
from datetime import date
from datetime import datetime
from typing import Any
from typing import Literal

from src.modules.fulfillment.application.services.crew_load_service import CrewLoadReader
from src.modules.fulfillment.application.services.engine_planning import load_engine_planning
from src.modules.fulfillment.application.use_cases.production_schedule._walk_inputs import (
    ScheduleWalkInputs,
)
from src.modules.fulfillment.domain.entities.admin_settings.planning import AdminPlanningSettings
from src.modules.fulfillment.domain.services.scheduling import ScheduleWalkResult
from src.modules.fulfillment.domain.services.scheduling.engine import EngineDeadlockError
from src.modules.fulfillment.domain.services.scheduling.engine import EngineError
from src.modules.fulfillment.domain.services.scheduling.engine import EngineRun
from src.modules.fulfillment.domain.services.scheduling.engine import EngineSnapshot
from src.modules.fulfillment.domain.services.scheduling.engine import EngineTimeBudgetError
from src.modules.fulfillment.domain.services.scheduling.engine import PeopleRecord
from src.modules.fulfillment.domain.services.scheduling.engine import has_people
from src.modules.fulfillment.domain.services.scheduling.engine import repair_schedule
from src.modules.fulfillment.domain.services.scheduling.engine import repair_schedule_with_people
from src.modules.fulfillment.domain.services.scheduling.engine.planning import EnginePlanning
from src.modules.fulfillment.domain.value_objects.plan_kind import SchedulerMode

# The order ids a failure keeps, the first ones.
KEPT_FAILURE_ORDER_IDS = 50

DatedBy = Literal["walk", "engine"]
FailureKind = Literal["deadlock", "time_budget", "error"]


@dataclass(frozen=True)
class EngineFailure:
    """Why the engine could not date a snapshot: a wait cycle it could not
    break, its time budget running out, or another engine error."""

    kind: FailureKind
    order_ids: tuple[int, ...] = ()
    detail: str | None = None

    def as_dict(self) -> dict[str, Any]:
        """The shape the shadow run stores in its summary."""
        document: dict[str, Any] = {"kind": self.kind, "order_ids": list(self.order_ids)}
        if self.detail is not None:
            document["detail"] = self.detail
        return document


@dataclass(frozen=True)
class EngineDating:
    """One engine run: its result or its failure, and how long it took."""

    run: EngineRun | None
    failure: EngineFailure | None
    run_time_ms: int

    @property
    def result(self) -> ScheduleWalkResult | None:
        return self.run.result if self.run is not None else None


@dataclass
class EngineDatingFailedError(Exception):
    """The recompute's engine run failed, so nothing was written. The
    recompute catches it under its lock, leaves the schedule marked stale
    and tells only a caller that walked in the request."""

    failure: EngineFailure
    args: tuple[object, ...] = field(default=(), init=False)

    def __str__(self) -> str:
        return f"The engine could not date the schedule ({self.failure.kind})."


def dates_with_engine(planning: AdminPlanningSettings) -> bool:
    """Whether the recompute and the board date with the engine."""
    return planning.scheduler_mode == SchedulerMode.EXPERIMENTAL


def engine_snapshot(
    inputs: ScheduleWalkInputs, now: datetime, planning: EnginePlanning | None
) -> EngineSnapshot:
    """The engine's snapshot of exactly what the walk reads."""
    return EngineSnapshot(
        machine_queues=inputs.machine_queues,
        machine_calendars=inputs.machine_calendars,
        pool_queues=inputs.pool_queues,
        pool_members=inputs.pool_members,
        manual_queue=inputs.manual_queue,
        manual_calendar=inputs.manual_calendar,
        unassigned=inputs.unassigned,
        now=now,
        planning=planning,
    )


async def experimental_snapshot(
    inputs: ScheduleWalkInputs,
    now: datetime,
    *,
    crew_load: CrewLoadReader | None,
    plan_with_people: bool,
    today: date,
) -> EngineSnapshot:
    """The snapshot the experimental mode dates. The people's planning
    inputs are read only while the setting asks for people; it is read in
    the caller's read transaction. Without a crew reader nobody is drawn."""
    if not plan_with_people or crew_load is None:
        return engine_snapshot(inputs, now, None)
    planning = await load_engine_planning(
        crew_load,
        contexts=engine_snapshot(inputs, now, None).contexts(),
        orders_by_id=inputs.orders_by_id,
        lots_by_id=inputs.prefetch.lots_by_id,
        plant=inputs.manual_calendar,
        machine_ids=sorted(inputs.machine_calendars),
        today=today,
    )
    return engine_snapshot(inputs, now, planning)


def timed_engine_run(
    run: Callable[[Callable[[], bool]], EngineRun], budget_seconds: float
) -> EngineDating:
    """One engine run within the time budget, asked between placements
    through `should_stop`, so the budget holds inside the worker thread."""
    started = time.perf_counter()
    deadline = time.monotonic() + budget_seconds
    result: EngineRun | None = None
    failure: EngineFailure | None = None
    try:
        result = run(lambda: time.monotonic() > deadline)
    except EngineDeadlockError as error:
        failure = EngineFailure("deadlock", error.order_ids[:KEPT_FAILURE_ORDER_IDS])
    except EngineTimeBudgetError:
        failure = EngineFailure("time_budget")
    except EngineError as error:
        failure = EngineFailure("error", detail=str(error))
    return EngineDating(result, failure, round((time.perf_counter() - started) * 1000))


def date_with_engine(snapshot: EngineSnapshot, budget_seconds: float) -> EngineDating:
    """Dates the snapshot with people when it holds a crew, otherwise
    without people. Runs in the worker thread."""
    if has_people(snapshot):
        return timed_engine_run(
            lambda stop: repair_schedule_with_people(snapshot, should_stop=stop), budget_seconds
        )
    return timed_engine_run(
        lambda stop: EngineRun(
            repair_schedule(snapshot, should_stop=stop), PeopleRecord({}, frozenset())
        ),
        budget_seconds,
    )


__all__ = [
    "DatedBy",
    "EngineDating",
    "EngineDatingFailedError",
    "EngineFailure",
    "date_with_engine",
    "dates_with_engine",
    "engine_snapshot",
    "experimental_snapshot",
    "timed_engine_run",
]
