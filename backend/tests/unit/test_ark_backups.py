"""Backups through Ark: the source list and the alert
decision, with fakes of the ports. A fake Ark client stands in for
the sidecar."""

from collections.abc import AsyncIterator
from collections.abc import Collection
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import UTC
from datetime import datetime
from datetime import timedelta

import pytest

from src.modules.platform.application.services.backup_alerts import BackupAlerts
from src.modules.platform.application.services.backup_sources import SourceSync
from src.modules.platform.domain.entities.ark import Problem
from src.modules.platform.domain.entities.backup_sources import Source
from src.modules.platform.domain.entities.backup_sources import fingerprint
from src.modules.platform.domain.services.backup_alerts import CHECK_GAP
from src.modules.platform.domain.services.backup_alerts import UNREACHABLE
from src.modules.platform.domain.services.backup_alerts import AlertBox
from src.modules.platform.domain.services.backup_alerts import AlertNotSentError
from src.modules.platform.domain.services.backup_alerts import AlertRecord
from src.modules.platform.domain.services.backup_alerts import claim_check
from tests.ark_fake import FakeArk
from tests.ark_fake import run

KEY = b"test-key"
DB = Source(id="db", kind="database", fields={})
LOCAL = Source(id="local", kind="dir", fields={"path": "/sources/local", "immutable": True})


# ─── Fakes of the module's ports ────────────────────────────────


class Provider:
    def __init__(self, *sources: Source) -> None:
        self.list = list(sources)

    async def sources(self) -> list[Source]:
        return list(self.list)


class Generation:
    def __init__(self) -> None:
        self.value = 0
        self.stamp: str | None = None

    async def bump_if_changed(self, fingerprint: str) -> int:
        if fingerprint != self.stamp:
            self.value += 1
            self.stamp = fingerprint
        return self.value

    async def raise_to(self, generation: int, fingerprint: str) -> int:
        self.value = max(self.value, generation)
        self.stamp = fingerprint
        return self.value


class Log:
    def __init__(self) -> None:
        self.record = AlertRecord()

    @asynccontextmanager
    async def locked(self) -> AsyncIterator[AlertBox]:
        box = AlertBox(self.record)
        yield box
        self.record = box.record


class Notifier:
    def __init__(self) -> None:
        self.mails: list[tuple[list[str], set[str]]] = []

    async def notify(self, problems: list[Problem], new: Collection[str]) -> None:
        self.mails.append(([problem.code for problem in problems], set(new)))


def sync_of(ark: FakeArk, provider: Provider | None = None) -> tuple[SourceSync, Generation]:
    generation = Generation()
    return SourceSync(ark, provider or Provider(DB), generation, KEY, busy_wait=0), generation


# ─── The source list ────────────────────────────────────────────


async def test_the_generation_rises_only_when_the_list_changes() -> None:
    ark = FakeArk()
    provider = Provider(DB)
    sync, _ = sync_of(ark, provider)
    await sync.send()
    await sync.send()
    assert ark.generation == 1
    provider.list.append(LOCAL)
    checks = await sync.send()
    assert ark.generation == 2
    assert [check.id for check in checks] == ["db", "local"]
    # A changed secret counts as a change, though Ark never shows it back.
    secret = Source(id="s3", kind="s3", fields={"secret_access_key": "a"})
    assert fingerprint([secret], KEY) != fingerprint(
        [Source(id="s3", kind="s3", fields={"secret_access_key": "b"})], KEY
    )


async def test_a_stale_generation_after_a_restore_is_sent_again_above_arks() -> None:
    ark = FakeArk()
    ark.generation = 7
    ark.sources = [LOCAL]
    sync, generation = sync_of(ark)
    await sync.send()
    assert ark.generation == 8
    assert generation.value == 8
    assert ark.sources == [DB]


async def test_a_busy_ark_is_asked_again() -> None:
    ark = FakeArk()
    ark.fail("put_sources", "state_busy", times=2, status=503)
    sync, _ = sync_of(ark)
    await sync.send()
    assert ark.calls.count("put_sources") == 3
    ark.fail("put_sources", "state_busy", times=3, status=503)
    with pytest.raises(Exception, match="state_busy"):
        await sync.send()


# ─── Alerts ─────────────────────────────────────────────────────


def alerts_of(ark: FakeArk, now: list[datetime]) -> tuple[BackupAlerts, Notifier, Log]:
    notifier, log = Notifier(), Log()
    return BackupAlerts(ark, log, notifier, lambda: now[0]), notifier, log


async def test_an_error_is_mailed_once_and_then_daily() -> None:
    ark = FakeArk()
    now = [datetime(2026, 12, 13, 8, tzinfo=UTC)]
    alerts, notifier, _ = alerts_of(ark, now)
    assert not await alerts.check()
    ark.problems = [
        Problem(code="backup_too_old", severity="error", message="old"),
        Problem(code="backup_paused", severity="warning", message="paused"),
    ]
    assert await alerts.check()
    assert notifier.mails == [(["backup_too_old"], {"backup_too_old"})]
    now[0] += timedelta(hours=5)
    assert not await alerts.check()
    ark.problems.append(Problem(code="dump_failed", severity="error", message="x"))
    assert await alerts.check()
    assert notifier.mails[-1][1] == {"dump_failed"}
    now[0] += timedelta(days=1)
    assert await alerts.check()
    assert notifier.mails[-1][1] == set()
    assert len(notifier.mails) == 3


async def test_a_mail_that_reached_nobody_is_sent_again_at_the_next_check() -> None:
    ark = FakeArk()
    ark.problems = [Problem(code="dump_failed", severity="error", message="x")]
    now = [datetime(2026, 12, 13, 8, tzinfo=UTC)]
    log, working = Log(), Notifier()

    class Broken:
        async def notify(self, problems: list[Problem], new: Collection[str]) -> None:
            raise AlertNotSentError

    assert not await BackupAlerts(ark, log, Broken(), lambda: now[0]).check()
    # The readiness probe still reports the problem.
    assert set(log.record.codes) == {"dump_failed"}
    now[0] += timedelta(hours=1)
    alerts = BackupAlerts(ark, log, working, lambda: now[0])
    assert await alerts.check()
    now[0] += timedelta(hours=1)
    assert not await alerts.check()
    assert [codes for codes, _ in working.mails] == [["dump_failed"]]


async def test_an_unreachable_ark_is_an_error() -> None:
    ark = FakeArk()
    ark.fail("status", "unreachable")
    alerts, notifier, _ = alerts_of(ark, [datetime(2026, 12, 13, tzinfo=UTC)])
    assert await alerts.check()
    assert notifier.mails == [([UNREACHABLE], {UNREACHABLE})]


async def test_only_one_process_takes_the_hourly_turn() -> None:
    now = datetime(2026, 12, 13, tzinfo=UTC)
    first = claim_check(AlertRecord(), now)
    assert first is not None
    assert claim_check(first, now + CHECK_GAP - timedelta(seconds=1)) is None
    assert claim_check(first, now + CHECK_GAP) is not None


async def test_the_check_notes_the_newest_good_and_failed_backup() -> None:
    ark = FakeArk()
    alerts, _, log = alerts_of(ark, [datetime(2026, 12, 13, 8, tzinfo=UTC)])
    ark.last_success = "2026-12-12T03:00:41Z"
    ark.last_run = replace(
        run(trigger="scheduled", state="failed"), finished="2026-12-13T03:00:10Z"
    )
    await alerts.check()
    good = datetime(2026, 12, 12, 3, 0, 41, tzinfo=UTC)
    failed = datetime(2026, 12, 13, 3, 0, 10, tzinfo=UTC)
    assert (log.record.last_success, log.record.last_failure) == (good, failed)

    # A failed restore test is no failed backup, and an Ark that lost its
    # state or does not answer takes neither time away.
    ark.last_success = None
    ark.last_run = replace(
        run(trigger="restore-test", state="failed"), finished="2026-12-13T05:00:00Z"
    )
    await alerts.check()
    ark.fail("status", "unreachable")
    await alerts.check()
    assert (log.record.last_success, log.record.last_failure) == (good, failed)
