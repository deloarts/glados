"""
Records a shadow run: while the scheduler mode is shadow, the constructive
engine dates the same inputs the forward walk reads, and the run stores the
engine's dates for the committed horizon beside what it found, so planners
see how the two schedulers compare before the engine dates anything itself.

The inputs are built exactly as the recompute builds them, together with the
engine's own planning inputs (the priorities, the steps' times, the
machines' planning rows and the people the crew load reads), and both
schedulers date that one snapshot in a worker thread, so a difference is the
schedulers' own and never a difference in what they read. The engine dates
the snapshot twice: without people and every plannable share at 100
percent, which must give the walk's dates and so checks the engine on real
data, and with people, the machines' plannable shares and their unattended
hours. Nothing is written to the orders. The validator checks all three
results, all three are scored, and each engine result is compared with the
walk's. The people terms of the score are counted for all three alike once
a crew exists. When an engine run fails, or runs out of its time budget,
the run is still recorded with the failure, so a failure is as visible as a
difference. The stored entries are the dates of the run with people. The snapshot is stored compressed with
its hash, so a run can be replayed later.

The run follows the nightly baseline and every Auto-Plan run.
"""

import time
import zlib
from collections.abc import Callable
from dataclasses import asdict
from dataclasses import dataclass
from datetime import datetime
from functools import partial
from typing import Any
from typing import Literal

from anyio import to_thread

from src.modules.fulfillment.application.services.crew_load_service import CrewLoadReader
from src.modules.fulfillment.application.services.engine_planning import load_engine_planning
from src.modules.fulfillment.application.services.scheduling_context import SchedulingRepos
from src.modules.fulfillment.application.services.scheduling_context import holiday_dates
from src.modules.fulfillment.application.use_cases.production_schedule._walk_inputs import (
    ScheduleWalkInputs,
)
from src.modules.fulfillment.application.use_cases.production_schedule._walk_inputs import (
    build_schedule_walk_inputs,
)
from src.modules.fulfillment.domain.entities.production_order import ProductionOrder
from src.modules.fulfillment.domain.entities.production_plan import ProductionPlan
from src.modules.fulfillment.domain.entities.production_plan import ProductionPlanEntry
from src.modules.fulfillment.domain.services.plan_baseline import commit_horizon_end
from src.modules.fulfillment.domain.services.scheduling import ScheduleWalkResult
from src.modules.fulfillment.domain.services.scheduling import schedule_all_propagated
from src.modules.fulfillment.domain.services.scheduling.engine import CONSTRUCTIVE_ENGINE
from src.modules.fulfillment.domain.services.scheduling.engine import CONSTRUCTIVE_ENGINE_VERSION
from src.modules.fulfillment.domain.services.scheduling.engine import EngineDeadlockError
from src.modules.fulfillment.domain.services.scheduling.engine import EngineError
from src.modules.fulfillment.domain.services.scheduling.engine import EngineRun
from src.modules.fulfillment.domain.services.scheduling.engine import EngineSnapshot
from src.modules.fulfillment.domain.services.scheduling.engine import EngineTimeBudgetError
from src.modules.fulfillment.domain.services.scheduling.engine import PeopleRecord
from src.modules.fulfillment.domain.services.scheduling.engine import PlanViolation
from src.modules.fulfillment.domain.services.scheduling.engine import account_schedule
from src.modules.fulfillment.domain.services.scheduling.engine import compare_schedules
from src.modules.fulfillment.domain.services.scheduling.engine import has_people
from src.modules.fulfillment.domain.services.scheduling.engine import repair_schedule
from src.modules.fulfillment.domain.services.scheduling.engine import repair_schedule_with_people
from src.modules.fulfillment.domain.services.scheduling.engine import score_people
from src.modules.fulfillment.domain.services.scheduling.engine import score_schedule
from src.modules.fulfillment.domain.services.scheduling.engine import snapshot_hash
from src.modules.fulfillment.domain.services.scheduling.engine import snapshot_to_json
from src.modules.fulfillment.domain.services.scheduling.engine import validate_schedule
from src.modules.fulfillment.domain.services.scheduling.engine.planning import EnginePlanning
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import (
    build_machine_calendar,
)
from src.modules.fulfillment.domain.value_objects.plan_kind import PlanKind
from src.modules.fulfillment.domain.value_objects.plan_kind import PlanStatus
from src.modules.fulfillment.domain.value_objects.plan_kind import SchedulerMode
from src.modules.fulfillment.ports.outbound.repositories.machine_calendar_repository import (
    IMachineCalendarRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.machine_downtime_repository import (
    IMachineDowntimeRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.machine_pool_repository import (
    IMachinePoolRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_machine_repository import (
    IProductionMachineRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_plan_repository import (
    IProductionPlanRepository,
)
from src.modules.platform.application.services.tenant_timezone import tenant_zone
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork
from src.shared_kernel.domain.services.clock import as_utc
from src.shared_kernel.domain.services.clock import now_utc

ShadowTrigger = Literal["nightly", "auto_plan"]

# The findings of the validator a run keeps, the first ones by order id;
# their count is kept in full.
_KEPT_VIOLATIONS = 50


@dataclass(frozen=True)
class _Outcome:
    document: bytes
    engine: ScheduleWalkResult | None
    run_time_ms: int
    summary: dict[str, Any]


class RecordShadowComparison:
    def __init__(
        self,
        plan_repo: IProductionPlanRepository,
        repos: SchedulingRepos,
        machine_repo: IProductionMachineRepository,
        calendar_repo: IMachineCalendarRepository,
        pool_repo: IMachinePoolRepository | None,
        downtime_repo: IMachineDowntimeRepository | None,
        *,
        crew_load: CrewLoadReader,
        uow: IUnitOfWork,
    ) -> None:
        self._plans = plan_repo
        self._repos = repos
        self._machines = machine_repo
        self._calendars = calendar_repo
        self._pools = pool_repo
        self._downtimes = downtime_repo
        self._crew_load = crew_load
        self._uow = uow

    async def execute(
        self, trigger: ShadowTrigger, now: datetime | None = None
    ) -> ProductionPlan | None:
        """Records one shadow run and returns it, or None while the scheduler
        mode is not shadow."""
        planning = await self._repos.settings.get_planning()
        if planning.scheduler_mode != SchedulerMode.SHADOW:
            return None
        settings = await self._repos.settings.get_production()
        zone = await tenant_zone(self._repos.settings)
        now = as_utc(now or now_utc())
        orders = await self._repos.orders.get_all_non_terminal()
        inputs = await build_schedule_walk_inputs(
            orders,
            self._repos,
            self._machines,
            self._calendars,
            self._pools,
            settings,
            settings.response_time_days,
            downtime_repo=self._downtimes,
            now=now,
            extra_lot_ids=await self._repos.lots.get_ids_with_external_work(),
            zone=zone,
        )
        today = now.astimezone(zone).date()
        calendar = build_machine_calendar(
            settings.default_weekly_hours,
            None,
            {},
            zone=zone,
            holidays=await holiday_dates(self._calendars),
        )
        horizon_end = commit_horizon_end(today, planning.commit_horizon_working_days, calendar)
        engine_planning = await load_engine_planning(
            self._crew_load,
            contexts=_snapshot(inputs, now, None).contexts(),
            orders_by_id=inputs.orders_by_id,
            lots_by_id=inputs.prefetch.lots_by_id,
            plant=inputs.manual_calendar,
            machine_ids=sorted(inputs.machine_calendars),
            today=today,
        )
        # The reads are done; the CPU phase runs outside their transaction.
        await self._uow.commit()

        outcome = await to_thread.run_sync(
            partial(
                _run,
                _snapshot(inputs, now, engine_planning),
                trigger,
                planning.engine_time_budget_seconds,
            )
        )
        plan = await self._plans.add(
            ProductionPlan(
                id=0,
                kind=PlanKind.SHADOW,
                scheduler_mode=SchedulerMode.SHADOW,
                engine=CONSTRUCTIVE_ENGINE,
                engine_version=CONSTRUCTIVE_ENGINE_VERSION,
                plan_day=today,
                created=now,
                status=PlanStatus.RECORDED,
                entries=_entries(outcome.engine, inputs.orders_by_id, horizon_end)
                if outcome.engine is not None
                else [],
                input_hash=snapshot_hash(outcome.document),
                snapshot=zlib.compress(outcome.document),
                run_time_ms=outcome.run_time_ms,
                score=outcome.summary,
            )
        )
        await self._uow.commit()
        failure = outcome.summary["failure"]
        log.info(
            f"Recorded a shadow run ({trigger}) over {len(orders)} order(s) in "
            f"{outcome.run_time_ms} ms: "
            + _moved_text(failure, outcome.summary["comparison"], "without people")
            + ", "
            + _moved_text(
                outcome.summary["failure_with_people"],
                outcome.summary["comparison_with_people"],
                "with people",
            )
            + "."
        )
        return plan


def _snapshot(
    inputs: ScheduleWalkInputs, now: datetime, planning: EnginePlanning | None
) -> EngineSnapshot:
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


def _moved_text(
    failure: dict[str, Any] | None, comparison: dict[str, Any] | None, label: str
) -> str:
    if failure:
        return f"the engine {label} failed ({failure['kind']})"
    moved = comparison["moved"] if comparison else 0
    return f"{moved} order(s) dated differently {label}"


def _run(snapshot: EngineSnapshot, trigger: ShadowTrigger, budget_seconds: int) -> _Outcome:
    """Dates the snapshot with the walk and twice with the engine, in the
    worker thread. The run time is the engine's run with people, measured on
    its own; each engine run has the whole time budget."""
    document = snapshot_to_json(snapshot)
    walk, _passes = schedule_all_propagated(
        {key: list(queue) for key, queue in snapshot.machine_queues.items()},
        dict(snapshot.machine_calendars),
        {key: list(queue) for key, queue in snapshot.pool_queues.items()},
        {key: list(ids) for key, ids in snapshot.pool_members.items()},
        list(snapshot.manual_queue),
        snapshot.manual_calendar,
        list(snapshot.unassigned),
        snapshot.now,
    )
    engine, failure, _ms = _timed(
        lambda stop: EngineRun(
            repair_schedule(snapshot, should_stop=stop), PeopleRecord({}, frozenset())
        ),
        budget_seconds,
    )
    people_run, people_failure, run_time_ms = _timed(
        lambda stop: repair_schedule_with_people(snapshot, should_stop=stop), budget_seconds
    )
    with_people = people_run.result if people_run is not None else None
    without_people = engine.result if engine is not None else None

    walk_violations = validate_schedule(snapshot, walk)
    engine_violations = (
        validate_schedule(snapshot, without_people) if without_people is not None else []
    )
    people_violations = (
        validate_schedule(snapshot, people_run.result, people_run.people)
        if people_run is not None
        else []
    )
    counts_people = has_people(snapshot)
    summary: dict[str, Any] = {
        "trigger": trigger,
        "orders": len(snapshot.contexts()),
        "walk": _score(snapshot, walk, walk_violations, counts_people),
        "engine": _score(snapshot, without_people, engine_violations, counts_people)
        if without_people is not None
        else None,
        "comparison": asdict(compare_schedules(snapshot, walk, without_people))
        if without_people is not None
        else None,
        "engine_with_people": _score(
            snapshot,
            people_run.result,
            people_violations,
            counts_people,
            people_run.people,
        )
        if people_run is not None
        else None,
        "comparison_with_people": asdict(compare_schedules(snapshot, walk, people_run.result))
        if people_run is not None
        else None,
        "violations": [
            *_listed(walk_violations, "walk"),
            *_listed(engine_violations, "engine"),
            *_listed(people_violations, "engine_with_people"),
        ][:_KEPT_VIOLATIONS],
        "failure": failure,
        "failure_with_people": people_failure,
    }
    return _Outcome(document, with_people, run_time_ms, summary)


def _timed(
    run: Callable[[Callable[[], bool]], EngineRun], budget_seconds: int
) -> tuple[EngineRun | None, dict[str, Any] | None, int]:
    """One engine run within the time budget: its result or its failure,
    and how long it took."""
    started = time.perf_counter()
    deadline = time.monotonic() + budget_seconds
    result: EngineRun | None = None
    failure: dict[str, Any] | None = None
    try:
        result = run(lambda: time.monotonic() > deadline)
    except EngineDeadlockError as error:
        failure = {"kind": "deadlock", "order_ids": list(error.order_ids[:_KEPT_VIOLATIONS])}
    except EngineTimeBudgetError:
        failure = {"kind": "time_budget", "order_ids": []}
    except EngineError as error:
        failure = {"kind": "error", "order_ids": [], "detail": str(error)}
    return result, failure, round((time.perf_counter() - started) * 1000)


def _score(
    snapshot: EngineSnapshot,
    result: ScheduleWalkResult,
    violations: list[PlanViolation],
    counts_people: bool,
    people: PeopleRecord | None = None,
) -> dict[str, Any]:
    """A schedule's score and its count of violations, with the people
    terms once a crew exists. A schedule that drew nobody is accounted."""
    score: dict[str, Any] = {
        **asdict(score_schedule(snapshot, result)),
        "violations": len(violations),
    }
    if counts_people:
        record = people if people is not None else account_schedule(snapshot, result)
        score.update(asdict(score_people(record)))
    return score


def _listed(violations: list[PlanViolation], scheduler: str) -> list[dict[str, Any]]:
    return [
        {
            "scheduler": scheduler,
            "order_id": v.order_id,
            "rule": v.rule,
            "other_order_id": v.other_order_id,
        }
        for v in violations
    ]


def _entries(
    result: ScheduleWalkResult, orders_by_id: dict[int, ProductionOrder], horizon_end: datetime
) -> list[ProductionPlanEntry]:
    """One entry per order the engine dated to start before the horizon
    ends, in queue order per machine, as the baseline records the walk's."""
    entries: list[ProductionPlanEntry] = []
    for scheduled in result.all_orders():
        order = orders_by_id.get(scheduled.order_id)
        if order is None or scheduled.planned_start is None:
            continue
        if as_utc(scheduled.planned_start) >= horizon_end:
            continue
        entries.append(
            ProductionPlanEntry(
                id=0,
                production_order_id=order.id,
                lot_position_id=order.lot_position_id,
                lot_id=order.lot_id,
                position_sequence=order.lot_position_sequence,
                production_order_number=order.production_order_number,
                machine_id=order.machine_id or scheduled.trial_machine_id,
                machine_pool_id=order.machine_pool_id,
                queue_sequence=order.queue_sequence,
                planned_start=scheduled.planned_start,
                planned_end=scheduled.planned_end,
                duration_minutes=order.estimated_duration_minutes,
            )
        )
    return sorted(
        entries,
        key=lambda e: (e.machine_id or 0, e.queue_sequence, e.production_order_id or 0),
    )
