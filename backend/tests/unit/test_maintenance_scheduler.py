"""
Unit tests for MaintenanceScheduler: the background-task wiring (interval
jobs, each firing immediately at start then on their own cadence, never
overlapping itself so a slow tick can never pile up) and the fail-open
exception handling of the jobs. CheckDiskSpace's own threshold and cooldown
logic is covered by test_check_disk_space.py; this only covers the scheduler
shell around it.
"""

import asyncio
import logging
from collections.abc import Awaitable
from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta

import src.modules.platform.adapters.outbound.external.schedules.system_schedule as system_schedule_module
from src.modules.platform.adapters.outbound.external.schedules.system_schedule import IntervalJob
from src.modules.platform.adapters.outbound.external.schedules.system_schedule import (
    MaintenanceScheduler,
)


async def _cancel(tasks: list[asyncio.Task[None]]) -> None:
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)


class _RecordedJobs:
    """Stands in for run_every and records what start() hands it, keyed by
    job name, so a test can read each job's interval without running it."""

    def __init__(self) -> None:
        self.intervals: dict[str, float] = {}

    async def __call__(self, interval_seconds: float, job: object, name: str) -> None:
        self.intervals[name] = interval_seconds


async def _noop() -> None:
    return None


def _scheduler_running(
    name: str, run: Callable[[], Awaitable[None]], *, interval_seconds: float | None = None
) -> MaintenanceScheduler:
    """A scheduler whose job `name` runs `run` instead of its own body, on
    its own interval unless `interval_seconds` is given, and whose other
    jobs do nothing."""
    jobs = [
        replace(
            job,
            run=run,
            interval_seconds=job.interval_seconds if interval_seconds is None else interval_seconds,
        )
        if job.name == name
        else replace(job, run=_noop)
        for job in MaintenanceScheduler().jobs
    ]
    return MaintenanceScheduler(jobs=jobs)


def _job(scheduler: MaintenanceScheduler, name: str) -> IntervalJob:
    return next(job for job in scheduler.jobs if job.name == name)


class _GatedRun:
    """A job body that holds each run open until the test releases it, so
    the test can step the loop one run at a time and see whether a second
    run ever starts beside an open one."""

    def __init__(self) -> None:
        self.active = 0
        self.max_active = 0
        self.runs = 0
        self._started: asyncio.Queue[None] = asyncio.Queue()
        self._released: asyncio.Queue[None] = asyncio.Queue()

    async def __call__(self) -> None:
        self.active += 1
        self.max_active = max(self.max_active, self.active)
        self._started.put_nowait(None)
        await self._released.get()
        self.active -= 1
        self.runs += 1

    async def step(self, runs: int) -> None:
        """Waits for each of `runs` runs to start, yields to the loop so an
        overlapping run would have the chance to start, then releases it;
        returns once the run after the last released one has started."""
        for _ in range(runs):
            await self._started.get()
            for _ in range(10):
                await asyncio.sleep(0)
            self._released.put_nowait(None)
        await self._started.get()


class TestStart:
    async def test_starts_the_three_maintenance_jobs(self, monkeypatch):
        recorded = _RecordedJobs()
        monkeypatch.setattr(system_schedule_module, "run_every", recorded)

        tasks = MaintenanceScheduler().start()
        await asyncio.gather(*tasks)

        assert recorded.intervals == {
            "disk_space_check": timedelta(minutes=15).total_seconds(),
            "retention_purge": timedelta(hours=1).total_seconds(),
            "agent_token_sweep": timedelta(hours=1).total_seconds(),
        }
        assert [task.get_name() for task in tasks] == [
            "disk-space-check",
            "retention-purge",
            "agent-token-sweep",
        ]

    async def test_cancelling_the_started_tasks_stops_them_cleanly(self):
        scheduler = MaintenanceScheduler(
            jobs=[replace(job, run=_noop) for job in MaintenanceScheduler().jobs]
        )
        tasks = scheduler.start()

        await asyncio.sleep(0)
        await _cancel(tasks)

        assert all(task.cancelled() for task in tasks)

    async def test_schedules_the_disk_space_job_every_15_minutes(self, monkeypatch):
        recorded = _RecordedJobs()
        monkeypatch.setattr(system_schedule_module, "run_every", recorded)

        await asyncio.gather(*MaintenanceScheduler().start())

        assert recorded.intervals["disk_space_check"] == timedelta(minutes=15).total_seconds()

    async def test_the_disk_space_job_never_overlaps_itself(self):
        check = _GatedRun()
        tasks = _scheduler_running("disk_space_check", check, interval_seconds=0).start()
        try:
            await asyncio.wait_for(check.step(runs=3), timeout=5)
        finally:
            await _cancel(tasks)

        assert check.runs > 1
        assert check.max_active == 1

    async def test_the_disk_space_job_first_run_is_immediate(self):
        ran = asyncio.Event()

        async def _check() -> None:
            ran.set()

        scheduler = _scheduler_running("disk_space_check", _check)
        tasks = scheduler.start()
        try:
            await asyncio.wait_for(ran.wait(), timeout=5)
        finally:
            await _cancel(tasks)


class TestTickFailsOpen:
    async def test_a_disk_check_that_raises_is_caught_and_logged_not_propagated(
        self, monkeypatch, glados_caplog
    ):
        def _raising_session_local():
            raise RuntimeError("DB unreachable")

        monkeypatch.setattr(system_schedule_module, "SessionLocal", _raising_session_local)
        scheduler = MaintenanceScheduler()

        await _job(scheduler, "disk_space_check").run()  # must not raise

        assert [r for r in glados_caplog.records if r.levelno == logging.ERROR]
