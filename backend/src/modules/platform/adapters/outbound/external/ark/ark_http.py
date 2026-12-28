"""
The `IArkClient` port on Ark's HTTP API (`/v1`), through httpx.

Answers are read leniently: a field Ark adds later is ignored and a field it
leaves out takes a neutral value, so a newer Ark does not break the page.
"""

from collections.abc import Mapping
from collections.abc import Sequence
from typing import Any

import httpx

from src.modules.platform.domain.entities.ark import ArkError
from src.modules.platform.domain.entities.ark import ArkStatus
from src.modules.platform.domain.entities.ark import Backup
from src.modules.platform.domain.entities.ark import BackupConfig
from src.modules.platform.domain.entities.ark import Cloud
from src.modules.platform.domain.entities.ark import CloudTest
from src.modules.platform.domain.entities.ark import Encryption
from src.modules.platform.domain.entities.ark import LastRestore
from src.modules.platform.domain.entities.ark import Pause
from src.modules.platform.domain.entities.ark import Problem
from src.modules.platform.domain.entities.ark import Run
from src.modules.platform.domain.entities.ark import RunIssue
from src.modules.platform.domain.entities.ark import RunProgress
from src.modules.platform.domain.entities.ark import StoredSource
from src.modules.platform.domain.entities.ark import StoredSources
from src.modules.platform.domain.entities.backup_sources import Source
from src.modules.platform.domain.entities.backup_sources import SourceCheck
from src.modules.platform.infrastructure.logging.logger import log

# Ark answers ordinary requests at once; a pre-migration dump waits up to ten
# minutes for a running backup and then dumps, so it gets far longer. Ark ends
# a dump that is stuck by itself, and giving up on one that still runs would
# only make the restarted container ask for another.
TIMEOUT = httpx.Timeout(10.0, connect=5.0)
PRE_MIGRATION_TIMEOUT = httpx.Timeout(4 * 60 * 60.0, connect=5.0)


def _str(value: Any) -> str | None:
    return value if isinstance(value, str) else None


def _int(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _dict(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def run_of(raw: Any) -> Run:
    data = _dict(raw)
    error = _dict(data.get("error"))
    progress = data.get("progress")
    progress_data = _dict(progress)
    return Run(
        id=str(data.get("id", "")),
        trigger=str(data.get("trigger", "")),
        state=str(data.get("state", "")),
        phase=_str(data.get("phase")),
        started=_str(data.get("started")),
        finished=_str(data.get("finished")),
        error_code=_str(error.get("code")),
        error_message=_str(error.get("message")),
        files_total=_int(data.get("files_total")),
        files_new=_int(data.get("files_new")),
        dump_bytes=_int(data.get("dump_bytes")),
        restore_test=_str(data.get("restore_test")),
        cloud=_str(data.get("cloud")),
        issues=[
            RunIssue(
                code=str(_dict(issue).get("code", "")),
                message=str(_dict(issue).get("message", "")),
                source=_str(_dict(issue).get("source")),
            )
            for issue in _list(data.get("issues"))
        ],
        progress=None
        if not isinstance(progress, Mapping)
        else RunProgress(
            source=_str(progress_data.get("source")),
            files_done=_int(progress_data.get("files_done")),
            files_total=_int(progress_data.get("files_total")),
            bytes_done=_int(progress_data.get("bytes_done")),
            bytes_total=_int(progress_data.get("bytes_total")),
            estimate=bool(progress_data.get("estimate")),
        ),
    )


def pause_of(raw: Any) -> Pause:
    data = _dict(raw)
    return Pause(
        paused=bool(data.get("paused")),
        since=_str(data.get("since")),
        until=_str(data.get("until")),
        reason=_str(data.get("reason")),
        run_in_progress=bool(data.get("run_in_progress")),
    )


def status_of(raw: Any) -> ArkStatus:
    data = _dict(raw)
    restore_test = _dict(data.get("last_restore_test"))
    restore = data.get("last_restore")
    restore_data = _dict(restore)
    encryption = _dict(data.get("encryption"))
    cloud = _dict(data.get("cloud"))
    return ArkStatus(
        ark_version=_str(data.get("ark_version")),
        configured=bool(data.get("configured")),
        healthy=bool(data.get("healthy")),
        problems=[
            Problem(
                code=str(_dict(problem).get("code", "")),
                severity=str(_dict(problem).get("severity", "error")),
                message=str(_dict(problem).get("message", "")),
            )
            for problem in _list(data.get("problems"))
        ],
        running=run_of(data["running"]) if isinstance(data.get("running"), Mapping) else None,
        last_run=run_of(data["last_run"]) if isinstance(data.get("last_run"), Mapping) else None,
        last_success=_str(data.get("last_success")),
        last_restore_test_finished=_str(restore_test.get("finished")),
        last_restore_test_ok=restore_test.get("ok")
        if isinstance(restore_test.get("ok"), bool)
        else None,
        last_restore=None
        if not isinstance(restore, Mapping)
        else LastRestore(
            backup=_str(restore_data.get("backup")),
            state=_str(restore_data.get("state")),
            started=_str(restore_data.get("started")),
            finished=_str(restore_data.get("finished")),
            error_message=_str(_dict(restore_data.get("error")).get("message"))
            or _str(restore_data.get("error")),
        ),
        paused=pause_of(data.get("paused")),
        sources_confirmed=_str(data.get("sources_confirmed")),
        next_run=_str(data.get("next_run")),
        encryption=Encryption(
            enabled=bool(encryption.get("enabled")), recipient=_str(encryption.get("recipient"))
        ),
        cloud=Cloud(
            enabled=bool(cloud.get("enabled")),
            endpoint=_str(cloud.get("endpoint")),
            bucket=_str(cloud.get("bucket")),
            prefix=_str(cloud.get("prefix")),
            lock_days=_int(cloud.get("lock_days")),
        ),
    )


def config_of(raw: Any) -> BackupConfig:
    data = _dict(raw)
    schedule = _dict(data.get("schedule"))
    retention = _dict(data.get("retention"))
    restore_test = _dict(data.get("restore_test"))
    default = BackupConfig()

    def value(section: Mapping[str, Any], key: str, fallback: int) -> int:
        found = _int(section.get(key))
        return fallback if found is None else found

    return BackupConfig(
        hour_utc=value(schedule, "hour_utc", default.hour_utc),
        keep_days=value(retention, "keep_days", default.keep_days),
        keep_min=value(retention, "keep_min", default.keep_min),
        pre_migration_revisions=value(
            retention, "pre_migration_revisions", default.pre_migration_revisions
        ),
        restore_weekday=value(restore_test, "weekday", default.restore_weekday),
    )


def config_body(config: BackupConfig) -> dict[str, Any]:
    return {
        "schedule": {"hour_utc": config.hour_utc},
        "retention": {
            "keep_days": config.keep_days,
            "keep_min": config.keep_min,
            "pre_migration_revisions": config.pre_migration_revisions,
        },
        "restore_test": {"weekday": config.restore_weekday},
    }


def backup_of(raw: Any) -> Backup:
    data = _dict(raw)
    return Backup(
        id=str(data.get("id", "")),
        trigger=str(data.get("trigger", "")),
        created=_str(data.get("created")),
        revision=_str(data.get("revision")),
        dump_bytes=_int(data.get("dump_bytes")),
        encrypted=bool(data.get("encrypted")),
        files=_int(data.get("files")),
        restore_tested=bool(data.get("restore_tested")),
        verified=bool(data.get("verified")),
        in_cloud=bool(data.get("in_cloud")),
    )


def stored_sources_of(raw: Any) -> StoredSources:
    data = _dict(raw)
    return StoredSources(
        generation=_int(data.get("generation")) or 0,
        received=_str(data.get("received")),
        confirmed=_str(data.get("confirmed")),
        accept_shrink=[str(entry) for entry in _list(data.get("accept_shrink"))],
        sources=[
            StoredSource(
                id=str(_dict(source).get("id", "")),
                kind=str(_dict(source).get("kind", "")),
                reachable=_dict(source).get("reachable")
                if isinstance(_dict(source).get("reachable"), bool)
                else None,
                error=_str(_dict(source).get("error")),
                checked=_str(_dict(source).get("checked")),
            )
            for source in _list(data.get("sources"))
        ],
    )


class HttpArkClient:
    def __init__(
        self, base_url: str, token: str, transport: httpx.AsyncBaseTransport | None = None
    ):
        self._base = base_url.rstrip("/") + "/v1"
        self._headers = {"Authorization": f"Bearer {token}"}
        self._transport = transport

    async def _call(
        self,
        method: str,
        path: str,
        *,
        json: Any = None,
        params: Mapping[str, Any] | None = None,
        limits: httpx.Timeout = TIMEOUT,
    ) -> Any:
        try:
            async with httpx.AsyncClient(
                base_url=self._base,
                headers=self._headers,
                timeout=limits,
                transport=self._transport,
            ) as client:
                response = await client.request(method, path, json=json, params=params)
        except httpx.HTTPError as exc:
            log.warning("Ark did not answer %s %s: %s", method, path, type(exc).__name__)
            raise ArkError("unreachable", "Ark does not answer.") from exc
        if response.status_code >= 400:
            try:
                body = _dict(response.json())
            except ValueError:
                body = {}
            code = str(body.get("code") or f"http_{response.status_code}")
            message = str(body.get("message") or "Ark refused the request.")
            raise ArkError(code, message, response.status_code)
        if not response.content:
            return None
        try:
            return response.json()
        except ValueError as exc:
            raise ArkError("invalid_answer", "Ark answered something unexpected.") from exc

    async def status(self) -> ArkStatus:
        return status_of(await self._call("GET", "/status"))

    async def put_sources(self, generation: int, sources: Sequence[Source]) -> list[SourceCheck]:
        body = {"generation": generation, "sources": [source.payload() for source in sources]}
        answer = _dict(await self._call("PUT", "/sources", json=body))
        return [
            SourceCheck(
                id=str(_dict(entry).get("id", "")),
                reachable=_dict(entry).get("reachable")
                if isinstance(_dict(entry).get("reachable"), bool)
                else None,
                error=_str(_dict(entry).get("error")),
            )
            for entry in _list(answer.get("sources"))
        ]

    async def get_sources(self) -> StoredSources:
        return stored_sources_of(await self._call("GET", "/sources"))

    async def accept_shrink(self, source_id: str) -> None:
        await self._call("POST", f"/sources/{source_id}/accept-shrink")

    async def get_config(self) -> BackupConfig:
        return config_of(await self._call("GET", "/config"))

    async def put_config(self, config: BackupConfig) -> BackupConfig:
        return config_of(await self._call("PUT", "/config", json=config_body(config)))

    async def start_run(self, trigger: str) -> Run:
        return run_of(await self._call("POST", "/runs", json={"trigger": trigger}))

    async def get_run(self, run_id: str) -> Run:
        return run_of(await self._call("GET", f"/runs/{run_id}"))

    async def runs(self, limit: int) -> list[Run]:
        answer = await self._call("GET", "/runs", params={"limit": limit})
        entries = _list(answer) or _list(_dict(answer).get("runs"))
        return [run_of(entry) for entry in entries]

    async def backups(self) -> list[Backup]:
        answer = await self._call("GET", "/backups")
        entries = _list(answer) or _list(_dict(answer).get("backups"))
        return [backup_of(entry) for entry in entries]

    async def pre_migration(self, revision: str) -> Run:
        body = {"trigger": "pre-migration", "revision": revision}
        return run_of(await self._call("POST", "/runs", json=body, limits=PRE_MIGRATION_TIMEOUT))

    async def pause(self, minutes: int, reason: str) -> Pause:
        body = {"minutes": minutes, "reason": reason}
        return pause_of(await self._call("PUT", "/pause", json=body))

    async def get_pause(self) -> Pause:
        return pause_of(await self._call("GET", "/pause"))

    async def end_pause(self) -> None:
        await self._call("DELETE", "/pause")

    async def test_cloud(self) -> CloudTest:
        answer = _dict(await self._call("POST", "/cloud/test"))
        return CloudTest(
            ok=bool(answer.get("ok")),
            code=_str(answer.get("code")),
            message=_str(answer.get("message")),
        )
