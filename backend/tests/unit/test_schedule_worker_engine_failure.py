"""
The `schedule` event worker and the periodic tick swallow an engine that
cannot date the schedule: the walk has logged it and left the schedule
stale, and raising it would only make the event bus retry the same failure
while holding the recompute lock. Any other error still propagates. Same
"no running app, no DB, no Redis" style as test_main_outbox_relay_lock.py.
"""

import pytest

import src.bootstrap.main as main_module
from src.modules.fulfillment.application.use_cases.production_schedule.engine_dating import (
    EngineDatingFailedError,
)
from src.modules.fulfillment.application.use_cases.production_schedule.engine_dating import (
    EngineFailure,
)
from src.modules.fulfillment.domain.events.schedule_events import ScheduleRecomputeRequested


class FakeSessionCtx:
    async def __aenter__(self) -> object:
        return object()

    async def __aexit__(self, *exc_info: object) -> bool:
        return False


class FailingWalk:
    def __init__(self, error: Exception) -> None:
        self.error = error
        self.calls: list[str] = []

    async def walk_covering(self, generation: int | None) -> None:
        self.calls.append("walk_covering")
        raise self.error

    async def execute_all(self) -> None:
        self.calls.append("execute_all")
        raise self.error


def _patch(monkeypatch, walk: FailingWalk) -> None:
    monkeypatch.setattr(main_module, "SessionLocal", lambda: FakeSessionCtx())
    monkeypatch.setattr(main_module, "build_schedule_walk", lambda db: walk)


def _engine_failure() -> EngineDatingFailedError:
    return EngineDatingFailedError(EngineFailure("deadlock", (1,)))


async def test_the_event_worker_swallows_an_engine_failure(monkeypatch):
    walk = FailingWalk(_engine_failure())
    _patch(monkeypatch, walk)

    await main_module._handle_schedule_event(ScheduleRecomputeRequested(generation=4), "1-0")

    assert walk.calls == ["walk_covering"]


async def test_the_tick_swallows_an_engine_failure(monkeypatch):
    walk = FailingWalk(_engine_failure())
    _patch(monkeypatch, walk)

    await main_module._walk_schedule()

    assert walk.calls == ["execute_all"]


async def test_the_event_worker_still_raises_any_other_error(monkeypatch):
    _patch(monkeypatch, FailingWalk(RuntimeError("database gone")))

    with pytest.raises(RuntimeError):
        await main_module._handle_schedule_event(ScheduleRecomputeRequested(generation=4), "1-0")
