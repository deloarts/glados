"""
Auto-Plan in the experimental scheduler mode: the run ends in a draft that
the engine dates and nothing writes, a confirm writes it when its queues are
unchanged and refuses it when they changed, and a discard drops it. The
refusal of the route without a stream, the permissions and an unknown draft
are covered over HTTP in test_api_auto_plan_draft.
"""

from datetime import UTC
from datetime import datetime

import pytest

from src.modules.fulfillment.application.dto.production_schedule_dto import AutoPlanCommand
from src.modules.fulfillment.application.services.promise_service import PromiseChange
from src.modules.fulfillment.application.services.promise_service import PromisePreview
from src.modules.fulfillment.application.services.promise_service import WalkOutcome
from src.modules.fulfillment.application.use_cases.production_schedule import (
    recompute_machine_schedule,
)
from src.modules.fulfillment.application.use_cases.production_schedule.auto_plan import AutoPlan
from src.modules.fulfillment.application.use_cases.production_schedule.auto_plan_review import (
    DRAFT_TTL_SECONDS,
)
from src.modules.fulfillment.application.use_cases.production_schedule.auto_plan_review import (
    AutoPlanDraftRecord,
)
from src.modules.fulfillment.application.use_cases.production_schedule.engine_dating import (
    EngineDating,
)
from src.modules.fulfillment.application.use_cases.production_schedule.engine_dating import (
    EngineFailure,
)
from src.modules.fulfillment.domain.errors import AutoPlanDraftNotFoundError
from src.modules.fulfillment.domain.errors import AutoPlanDraftStaleError
from src.modules.fulfillment.domain.errors import AutoPlanDraftUndatedError
from src.modules.fulfillment.domain.value_objects.auto_plan_algorithm import AutoPlanAlgorithm
from src.modules.fulfillment.domain.value_objects.plan_kind import SchedulerMode
from src.modules.fulfillment.domain.value_objects.production_status import ProductionOrderStatus
from src.modules.fulfillment.domain.value_objects.promise_status import PromiseStatus
from tests.unit._scheduling_clock import pin_scheduling_clock
from tests.unit.auto_plan._helpers import SYSTEM_ACTOR
from tests.unit.auto_plan._helpers import build_auto_plan
from tests.unit.auto_plan._helpers import make_lot
from tests.unit.auto_plan._helpers import make_machine
from tests.unit.auto_plan._helpers import make_order
from tests.unit.auto_plan.fakes import FakeOrderRepo
from tests.unit.auto_plan.fakes import MemoryDraftStore

NOW = datetime(2026, 1, 5, 7, 0, tzinfo=UTC)


class OneLotTurns:
    """A promise preview that says lot 1 turns from green to red."""

    def __init__(self) -> None:
        self.outcomes: list[WalkOutcome] = []

    async def preview(self, outcome: WalkOutcome) -> PromisePreview:
        self.outcomes.append(outcome)
        change = PromiseChange(
            id=1,
            number="L-1",
            target_date=None,
            before_status=PromiseStatus.GREEN,
            after_status=PromiseStatus.RED,
            before_finish=None,
            after_finish=NOW,
        )
        return PromisePreview(lots=[change], projects=[])


def _rig(
    store: MemoryDraftStore,
    *,
    preview: OneLotTurns | None = None,
    mode: SchedulerMode = SchedulerMode.EXPERIMENTAL,
) -> tuple[AutoPlan, FakeOrderRepo]:
    """Two machines and two orders queued on the first, so a run that may
    assign machines moves the second to the second machine."""
    return build_auto_plan(
        [make_lot(1)],
        [
            make_order(1, lot_id=1, machine_id=1, queue_sequence=1, duration_minutes=240),
            make_order(2, lot_id=1, machine_id=1, queue_sequence=2, duration_minutes=240),
        ],
        [make_machine(1), make_machine(2)],
        scheduler_mode=mode,
        draft_store=store,
        promise_preview=preview,
    )


def _queues(repo: FakeOrderRepo) -> dict[int, tuple[int | None, int]]:
    return {o.id: (o.machine_id, o.queue_sequence) for o in repo.orders.values()}


_ASSIGN = AutoPlanCommand(assign_machines=True, algorithm="shortest_processing_time")


async def test_a_run_ends_in_a_draft_and_writes_nothing(monkeypatch) -> None:
    pin_scheduling_clock(monkeypatch, NOW)
    store = MemoryDraftStore()
    auto_plan, repo = _rig(store)
    before = _queues(repo)
    commands: list[AutoPlanCommand] = []
    load = auto_plan._load_machine_context

    async def spy(cmd: AutoPlanCommand):  # type: ignore[no-untyped-def]
        commands.append(cmd)
        return await load(cmd)

    monkeypatch.setattr(auto_plan, "_load_machine_context", spy)

    result = await auto_plan.execute(SYSTEM_ACTOR, _ASSIGN)

    assert _queues(repo) == before
    assert result.draft is not None
    assert {p.order_id: p.after_machine_id for p in result.proposals} == {1: 1, 2: 2}
    assert all(p.after_planned_start is not None for p in result.proposals)
    assert store.ttls[SYSTEM_ACTOR.id] == DRAFT_TTL_SECONDS
    assert AutoPlanDraftRecord.from_json(store.drafts[SYSTEM_ACTOR.id]).id == result.draft.id
    # The draft places by the fixed order, whatever algorithm was asked for.
    assert [c.algorithm for c in commands] == [AutoPlanAlgorithm.default().value]


async def test_the_review_lists_the_promises_the_draft_turns(monkeypatch) -> None:
    pin_scheduling_clock(monkeypatch, NOW)
    preview = OneLotTurns()
    auto_plan, _repo = _rig(MemoryDraftStore(), preview=preview)

    result = await auto_plan.execute(SYSTEM_ACTOR, _ASSIGN)

    assert result.draft is not None
    [lot] = result.draft.lots
    assert (lot.before_status, lot.after_status, lot.turns) == ("green", "red", True)
    # The preview reads the engine's dates of the draft.
    assert set(preview.outcomes[0].scheduled) == {1, 2}


async def test_a_confirm_writes_the_draft(monkeypatch) -> None:
    pin_scheduling_clock(monkeypatch, NOW)
    store = MemoryDraftStore()
    auto_plan, repo = _rig(store)
    drafted = await auto_plan.execute(SYSTEM_ACTOR, _ASSIGN)
    assert drafted.draft is not None

    result = await auto_plan.confirm(SYSTEM_ACTOR, drafted.draft.id)

    assert (result.written, result.walk_failed) == (2, False)
    assert repo.orders[2].machine_id == 2
    assert repo.orders[2].planned_start is not None
    assert SYSTEM_ACTOR.id not in store.drafts


async def test_a_confirm_after_a_queue_changed_writes_nothing(monkeypatch) -> None:
    pin_scheduling_clock(monkeypatch, NOW)
    store = MemoryDraftStore()
    auto_plan, repo = _rig(store)
    drafted = await auto_plan.execute(SYSTEM_ACTOR, _ASSIGN)
    assert drafted.draft is not None
    # Someone starts the first order meanwhile.
    repo.orders[1].status = ProductionOrderStatus.IN_PROGRESS
    repo.orders[1].actual_start = NOW

    with pytest.raises(AutoPlanDraftStaleError):
        await auto_plan.confirm(SYSTEM_ACTOR, drafted.draft.id)

    assert repo.orders[2].machine_id == 1
    assert SYSTEM_ACTOR.id not in store.drafts


async def test_a_confirm_of_a_replaced_draft_is_refused(monkeypatch) -> None:
    pin_scheduling_clock(monkeypatch, NOW)
    auto_plan, _repo = _rig(MemoryDraftStore())
    first = await auto_plan.execute(SYSTEM_ACTOR, _ASSIGN)
    await auto_plan.execute(SYSTEM_ACTOR, _ASSIGN)
    assert first.draft is not None

    with pytest.raises(AutoPlanDraftNotFoundError):
        await auto_plan.confirm(SYSTEM_ACTOR, first.draft.id)


async def test_a_discard_drops_only_the_named_draft(monkeypatch) -> None:
    pin_scheduling_clock(monkeypatch, NOW)
    store = MemoryDraftStore()
    auto_plan, _repo = _rig(store)
    drafted = await auto_plan.execute(SYSTEM_ACTOR, _ASSIGN)
    assert drafted.draft is not None

    await auto_plan.discard(SYSTEM_ACTOR, "another")
    assert SYSTEM_ACTOR.id in store.drafts
    await auto_plan.discard(SYSTEM_ACTOR, drafted.draft.id)
    assert SYSTEM_ACTOR.id not in store.drafts


async def test_a_plan_the_engine_cannot_date_keeps_no_draft(monkeypatch) -> None:
    pin_scheduling_clock(monkeypatch, NOW)

    def failing(*_args: object) -> EngineDating:
        return EngineDating(None, EngineFailure("deadlock", (1, 2)), 4)

    monkeypatch.setattr(recompute_machine_schedule, "date_with_engine", failing)
    store = MemoryDraftStore()
    auto_plan, repo = _rig(store)
    before = _queues(repo)

    with pytest.raises(AutoPlanDraftUndatedError):
        await auto_plan.execute(SYSTEM_ACTOR, _ASSIGN)

    assert store.drafts == {}
    assert _queues(repo) == before


async def test_the_current_mode_still_writes_at_once(monkeypatch) -> None:
    pin_scheduling_clock(monkeypatch, NOW)
    auto_plan, repo = _rig(MemoryDraftStore(), mode=SchedulerMode.CURRENT)

    result = await auto_plan.execute(SYSTEM_ACTOR, _ASSIGN)

    assert result.draft is None
    assert repo.orders[2].machine_id == 2
