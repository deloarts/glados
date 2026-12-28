"""
Backups through Ark: the routes of the settings, the source list built from
the storage settings, the hourly work with its alert mail, and the copy of
Ark's settings that a restore brings back. A fake client stands in for Ark.
"""

from collections.abc import Awaitable
from collections.abc import Callable
from collections.abc import Iterator

import httpx
import pytest
from sqlalchemy import delete
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from src.bootstrap.main import app
from src.modules.platform.adapters.inbound.api.deps.ark import get_ark_client
from src.modules.platform.adapters.outbound.external.ark.factory import create_hourly_backup_work
from src.modules.platform.adapters.outbound.external.ark.sources import ArkSourceProvider
from src.modules.platform.adapters.outbound.external.mail.smtp_mail_service import SmtpMailService
from src.modules.platform.adapters.outbound.persistence.backup_state import (
    StandaloneBackupConfigMirror,
)
from src.modules.platform.adapters.outbound.persistence.models.admin_settings_model.mail import (
    AdminMailSettingsOrmModel,
)
from src.modules.platform.adapters.outbound.persistence.models.admin_settings_model.storage import (
    AdminStorageSettingsOrmModel,
)
from src.modules.platform.adapters.outbound.persistence.session import SessionLocal
from src.modules.platform.domain.entities.ark import BackupConfig
from src.modules.platform.domain.entities.ark import LastRestore
from src.modules.platform.domain.entities.ark import Problem
from src.modules.platform.domain.entities.backup_sources import Source
from src.modules.platform.domain.exceptions import SmtpDeliveryError
from src.modules.platform.domain.value_objects.storage_provider import StorageProvider
from src.modules.platform.infrastructure.config.settings import StorageSettings
from src.read.adapters.outbound.persistence.metrics_source import SqlAlchemyRedisMetricsSource
from tests.ark_fake import FakeArk

BACKUPS = "/api/v1/web/admin/settings/backups"
DB = Source("db", "database")
AuthClient = Callable[..., Awaitable[httpx.AsyncClient]]


@pytest.fixture
def ark() -> Iterator[FakeArk]:
    fake = FakeArk()
    app.dependency_overrides[get_ark_client] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_ark_client, None)


# ── Routes ────────────────────────────────────────────────────────────


async def test_without_ark_the_overview_says_so(auth_client: AuthClient) -> None:
    admin = await auth_client(["read:settings", "write:settings"])

    body = (await admin.get(BACKUPS)).json()
    refused = await admin.post(f"{BACKUPS}/runs", json={"trigger": "manual"})

    assert body == {
        "enabled": False,
        "status": None,
        "config": None,
        "sources": None,
        "runs": [],
        "backups": [],
    }
    assert (refused.status_code, refused.json()["code"]) == (409, "BackupsDisabledError")


async def test_the_overview_and_the_runs(auth_client: AuthClient, ark: FakeArk) -> None:
    admin = await auth_client(["read:settings", "write:settings"])

    body = (await admin.get(BACKUPS)).json()
    assert body["enabled"] is True
    assert body["status"]["next_run"] == "2026-12-14T03:00:00Z"
    assert body["config"]["keep_days"] == 14
    assert body["runs"][0]["state"] == "succeeded"
    assert len(body["backups"]) == 1

    started = await admin.post(f"{BACKUPS}/runs", json={"trigger": "restore-test"})
    assert started.status_code == 202, started.text
    assert ark.runs_started == ["restore-test"]
    # Pre-migration dumps belong to the container entrypoint.
    refused = await admin.post(f"{BACKUPS}/runs", json={"trigger": "pre-migration"})
    assert refused.status_code == 422

    run = await admin.get(f"{BACKUPS}/runs/{started.json()['id']}")
    assert run.json()["state"] == "running"

    cloud = await admin.post(f"{BACKUPS}/cloud/test")
    assert cloud.json() == {"ok": False, "code": "cloud_disabled", "message": "No cloud tier"}


async def test_a_changed_config_reaches_ark_the_copy_and_the_audit_log(
    auth_client: AuthClient, ark: FakeArk
) -> None:
    admin = await auth_client(["read:settings", "write:settings"])
    config = {
        "hour_utc": 0,
        "keep_days": 30,
        "keep_min": 7,
        "pre_migration_revisions": 5,
        "restore_weekday": 7,
    }

    saved = await admin.put(f"{BACKUPS}/config", json=config)
    too_late = await admin.put(f"{BACKUPS}/config", json={**config, "hour_utc": 24})

    assert saved.status_code == 200, saved.text
    assert saved.json() == config
    assert too_late.status_code == 422
    assert ark.config == BackupConfig(hour_utc=0, keep_days=30)
    stored = await StandaloneBackupConfigMirror(SessionLocal).stored()
    assert stored is not None
    assert stored.config == ark.config
    audit = (await admin.get("/api/v1/web/admin/settings/audit")).json()["items"]
    assert "keep_days=30" in audit[0]["summary"]


async def test_a_shrunk_source_can_be_accepted(auth_client: AuthClient, ark: FakeArk) -> None:
    admin = await auth_client(["read:settings", "write:settings"])
    ark.sources = [DB]

    accepted = await admin.post(f"{BACKUPS}/sources/db/accept-shrink")
    unknown = await admin.post(f"{BACKUPS}/sources/media/accept-shrink")

    assert accepted.status_code == 204
    assert ark.accepted == ["db"]
    assert (unknown.status_code, unknown.json()["code"]) == (404, "BackupNotFoundError")


@pytest.mark.parametrize(
    ("ark_code", "status", "code"),
    [
        ("run_in_progress", 409, "BackupRunInProgressError"),
        ("paused", 409, "BackupPausedError"),
        ("internal_error", 503, "BackupServiceUnavailableError"),
        ("unreachable", 503, "BackupServiceUnavailableError"),
    ],
)
async def test_arks_refusals_become_error_codes(
    auth_client: AuthClient, ark: FakeArk, ark_code: str, status: int, code: str
) -> None:
    admin = await auth_client(["read:settings", "write:settings"])
    ark.fail("start_run", ark_code)

    refused = await admin.post(f"{BACKUPS}/runs", json={"trigger": "manual"})

    assert (refused.status_code, refused.json()["code"]) == (status, code)
    assert "from the fake" not in refused.text


async def test_the_routes_need_the_settings_permissions(
    auth_client: AuthClient, ark: FakeArk
) -> None:
    reader = await auth_client(["read:settings"])
    assert (await reader.get(BACKUPS)).status_code == 200
    config = {
        "hour_utc": 1,
        "keep_days": 14,
        "keep_min": 7,
        "pre_migration_revisions": 5,
        "restore_weekday": 7,
    }
    for answer in (
        await reader.post(f"{BACKUPS}/runs", json={"trigger": "manual"}),
        await reader.put(f"{BACKUPS}/config", json=config),
        await reader.post(f"{BACKUPS}/sources/db/accept-shrink"),
        await reader.post(f"{BACKUPS}/cloud/test"),
    ):
        assert answer.status_code == 403
    assert ark.runs_started == []
    assert ark.config == BackupConfig()

    outsider = await auth_client([], username="outsider", email="outsider@example.com")
    assert (await outsider.get(BACKUPS)).status_code == 403
    assert (await outsider.get(f"{BACKUPS}/runs/2026-12-13T03:00:00Z")).status_code == 403


# ── The source list ───────────────────────────────────────────────────

S3 = StorageSettings(
    endpoint_url="http://seaweedfs:8333", access_key="key", secret_key="secret", bucket_name="b"
)


async def _set_storage(db: AsyncSession, provider: str, *, enabled: bool = True) -> None:
    await db.execute(
        update(AdminStorageSettingsOrmModel).values(provider=provider, enabled=enabled)
    )
    await db.commit()


@pytest.mark.parametrize("enabled", [True, False])
async def test_the_local_store_is_listed_also_while_storage_is_off(
    db: AsyncSession, enabled: bool
) -> None:
    await _set_storage(db, "local", enabled=enabled)

    sources = await ArkSourceProvider(SessionLocal, S3).sources()

    assert [source.payload() for source in sources] == [
        {"id": "db", "kind": "database"},
        {"id": "local", "kind": "dir", "path": "/sources/local", "immutable": True},
    ]


async def test_the_s3_store_is_listed_with_the_connection_of_the_env(db: AsyncSession) -> None:
    await _set_storage(db, "s3")

    sources = await ArkSourceProvider(SessionLocal, S3).sources()

    assert [source.id for source in sources] == ["db", "s3"]
    assert sources[1].payload() == {
        "id": "s3",
        "kind": "s3",
        "endpoint": "http://seaweedfs:8333",
        "bucket": "b",
        "prefix": "",
        "region": "us-east-1",
        "path_style": True,
        "access_key_id": "key",
        "secret_access_key": "secret",
        "immutable": True,
    }


async def test_an_unreachable_s3_store_leaves_only_the_database(db: AsyncSession) -> None:
    await _set_storage(db, "s3")

    sources = await ArkSourceProvider(SessionLocal, StorageSettings()).sources()

    assert [source.id for source in sources] == ["db"]


async def test_the_env_names_the_store_of_a_database_without_settings(db: AsyncSession) -> None:
    await db.execute(delete(AdminStorageSettingsOrmModel))
    await db.commit()

    storage = S3.model_copy(update={"provider": StorageProvider.S3})
    sources = await ArkSourceProvider(SessionLocal, storage).sources()

    assert [source.id for source in sources] == ["db", "s3"]


# ── The hourly work ───────────────────────────────────────────────────


@pytest.fixture
async def mail_settings(db: AsyncSession) -> None:
    db.add(AdminMailSettingsOrmModel(id=1))
    await db.commit()


@pytest.mark.usefixtures("mail_settings")
async def test_the_hourly_work_sends_the_sources_and_mails_a_problem_once(
    ark: FakeArk, monkeypatch: pytest.MonkeyPatch
) -> None:
    mails: list[tuple[str, str]] = []

    async def record(_self: SmtpMailService, task_name: str, message: str) -> None:
        mails.append((task_name, message))

    monkeypatch.setattr(SmtpMailService, "send_schedule_error", record)
    ark.problems = [Problem(code="backup_too_old", severity="error", message="No backup")]
    work = create_hourly_backup_work(ark)

    await work.run()
    # Another worker within the hour skips its turn.
    await work.run()

    assert [source.id for source in ark.sources] == ["db", "local"]
    assert ark.calls.count("put_sources") == 1
    assert mails == [("backup", "[new] backup_too_old: No backup")]


@pytest.mark.usefixtures("mail_settings")
async def test_a_failing_mail_does_not_break_the_hourly_work(
    ark: FakeArk, monkeypatch: pytest.MonkeyPatch
) -> None:
    attempts: list[str] = []

    async def fail(_self: SmtpMailService, task_name: str, _message: str) -> None:
        attempts.append(task_name)
        raise OSError("mail server down")

    monkeypatch.setattr(SmtpMailService, "send_schedule_error", fail)
    ark.problems = [Problem(code="backup_too_old", severity="error", message="No backup")]

    await create_hourly_backup_work(ark).run()

    assert attempts == ["backup"]


@pytest.mark.usefixtures("mail_settings")
async def test_an_unreachable_mail_server_leaves_the_alert_due(
    ark: FakeArk, db: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    await db.execute(
        update(AdminMailSettingsOrmModel).values(
            enabled=True, alert_recipients=["ops@example.com"], from_address="glados@example.com"
        )
    )
    await db.commit()
    sent: list[str] = []
    reachable = False

    async def deliver(_self: SmtpMailService, to: str, subject: str, body: str) -> None:
        if not reachable:
            raise SmtpDeliveryError("mail server down")
        sent.append(to)

    monkeypatch.setattr(SmtpMailService, "_send", deliver)
    ark.problems = [Problem(code="backup_too_old", severity="error", message="No backup")]
    alerts = create_hourly_backup_work(ark)._alerts

    assert not await alerts.check()
    reachable = True
    assert await alerts.check()
    assert not await alerts.check()
    assert sent == ["ops@example.com"]


async def test_a_new_ark_gets_its_configuration(ark: FakeArk) -> None:
    work = create_hourly_backup_work(ark)
    ark.configured = False
    await work.configure()
    assert ark.calls[-2:] == ["get_config", "put_config"]
    ark.configured = True
    ark.calls.clear()
    await work.configure()
    assert ark.calls == ["status"]


def _restore(started: str, state: str) -> LastRestore:
    return LastRestore(
        backup="2026-12-13T03-00-00Z",
        state=state,
        started=started,
        finished=None,
        error_message=None,
    )


async def test_a_restored_database_sends_its_configuration_once(ark: FakeArk) -> None:
    work = create_hourly_backup_work(ark)
    ark.config = BackupConfig(keep_days=21, hour_utc=1)
    await work.mirror_config()
    # A rebuilt server: its Ark was configured with the defaults before the
    # restore brought back the database with the admin's settings.
    ark.config = BackupConfig()
    ark.last_restore = _restore("2026-12-13T19:56:00Z", "awaiting_app_start")
    await work.configure()
    assert ark.config == BackupConfig(keep_days=21, hour_utc=1)
    # Later changes are Ark's again: the same restore is not sent twice.
    ark.config = BackupConfig(keep_days=30)
    await work.mirror_config()
    ark.calls.clear()
    await work.configure()
    assert "put_config" not in ark.calls
    # A failed restore brought nothing back.
    ark.config = BackupConfig()
    ark.last_restore = _restore("2026-12-14T08:00:00Z", "failed")
    await work.configure()
    assert ark.config == BackupConfig()
    # A new Ark without a restore gets the copy instead of its defaults.
    ark.last_restore = None
    ark.configured = False
    await work.configure()
    assert ark.config == BackupConfig(keep_days=30)


@pytest.mark.parametrize("failing", ["status", "put_config"])
async def test_a_restored_configuration_survives_an_ark_that_refuses_it(
    ark: FakeArk, failing: str
) -> None:
    work = create_hourly_backup_work(ark)
    ark.config = BackupConfig(keep_days=90)
    await work.sync_config()
    ark.config = BackupConfig()
    ark.last_restore = _restore("2026-12-13T19:56:00Z", "awaiting_app_start")
    ark.fail(failing, "unavailable")

    await work.sync_config()
    assert ark.config == BackupConfig()
    # The next turn still finds the restored settings and sends them.
    await work.sync_config()
    assert ark.config == BackupConfig(keep_days=90)


async def test_the_gauges_read_what_the_hourly_work_stored(
    ark: FakeArk, mail_settings: None
) -> None:
    source = SqlAlchemyRedisMetricsSource()
    assert await source.backup_last_success_ts() is None
    assert await source.backup_last_failure_ts() is None

    ark.last_success = "2026-12-13T03:00:41Z"
    await create_hourly_backup_work(ark).run()

    assert await source.backup_last_success_ts() == 1797130841.0
    assert await source.backup_last_failure_ts() is None
