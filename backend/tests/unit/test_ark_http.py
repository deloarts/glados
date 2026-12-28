"""The HTTP client of Ark's API, against a mocked transport: requests, answers and errors."""

import json
from typing import Any

import httpx
import pytest

from src.modules.platform.adapters.outbound.external.ark.ark_http import HttpArkClient
from src.modules.platform.domain.entities.ark import ArkError
from src.modules.platform.domain.entities.ark import BackupConfig
from src.modules.platform.domain.entities.backup_sources import Source

STATUS = {
    "api_version": 1,
    "ark_version": "0.1.0",
    "configured": True,
    "healthy": False,
    "problems": [{"code": "backup_too_old", "severity": "error", "message": "No backup yet."}],
    "running": None,
    "last_run": {
        "id": "2026-12-13T03:00:00Z",
        "trigger": "scheduled",
        "state": "failed",
        "error": {"code": "dump_failed", "message": "pg_dump failed"},
        "progress": {"source": "local", "files_done": 2, "files_total": 4},
        "issues": [{"code": "source_unreachable", "message": "x", "source": "s3"}],
    },
    "last_success": None,
    "last_restore_test": {"finished": "2026-12-12T03:04:10Z", "ok": True, "error": None},
    "last_restore": {"backup": "b1", "state": "awaiting_app_start", "error": None},
    "paused": {
        "paused": False,
        "since": None,
        "until": None,
        "reason": None,
        "run_in_progress": False,
    },
    "sources_confirmed": "2026-12-13T09:00:02Z",
    "next_run": "2026-12-14T03:00:00Z",
    "encryption": {"enabled": True, "recipient": "age1example"},
    "cloud": {"enabled": False},
}


def client_with(handler: Any) -> tuple[HttpArkClient, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        result: httpx.Response = handler(request)
        return result

    return HttpArkClient("http://ark:8080/", "secret-token", httpx.MockTransport(record)), seen


async def test_status_is_parsed_and_the_token_is_sent() -> None:
    client, seen = client_with(lambda request: httpx.Response(200, json=STATUS))
    status = await client.status()
    assert str(seen[0].url) == "http://ark:8080/v1/status"
    assert seen[0].headers["Authorization"] == "Bearer secret-token"
    assert [problem.code for problem in status.problems] == ["backup_too_old"]
    assert status.problems[0].is_error
    assert status.last_run is not None
    assert status.last_run.error_code == "dump_failed"
    assert status.last_run.progress is not None
    assert status.last_run.progress.files_total == 4
    assert status.last_run.issues[0].source == "s3"
    assert status.last_restore is not None
    assert status.last_restore.state == "awaiting_app_start"
    assert status.last_restore_test_ok is True
    assert status.encryption.recipient == "age1example"
    assert status.cloud.enabled is False


async def test_sources_go_out_with_their_generation() -> None:
    answer = {"generation": 3, "sources": [{"id": "db", "reachable": True, "error": None}]}
    client, seen = client_with(lambda request: httpx.Response(200, json=answer))
    checks = await client.put_sources(3, [Source(id="db", kind="database", fields={})])
    body = json.loads(seen[0].content)
    assert seen[0].method == "PUT"
    assert body == {"generation": 3, "sources": [{"id": "db", "kind": "database"}]}
    assert checks[0].reachable is True


async def test_the_config_keeps_zero_and_maps_both_ways() -> None:
    stored = {
        "schedule": {"hour_utc": 0},
        "retention": {"keep_days": 30, "keep_min": 7, "pre_migration_revisions": 5},
        "restore_test": {"weekday": 1},
    }
    client, seen = client_with(lambda request: httpx.Response(200, json=stored))
    config = await client.put_config(BackupConfig(hour_utc=0, keep_days=30, restore_weekday=1))
    assert json.loads(seen[0].content) == stored
    assert config == BackupConfig(hour_utc=0, keep_days=30, restore_weekday=1)


async def test_errors_carry_arks_code() -> None:
    client, _ = client_with(
        lambda request: httpx.Response(409, json={"code": "run_in_progress", "message": "busy"})
    )
    with pytest.raises(ArkError) as caught:
        await client.start_run("manual")
    assert (caught.value.code, caught.value.status) == ("run_in_progress", 409)

    client, _ = client_with(lambda request: httpx.Response(502, text="<html>proxy</html>"))
    with pytest.raises(ArkError) as caught:
        await client.backups()
    assert caught.value.code == "http_502"


async def test_an_unreachable_ark_is_one_code() -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    client, _ = client_with(refuse)
    with pytest.raises(ArkError) as caught:
        await client.status()
    assert caught.value.code == "unreachable"


async def test_lists_and_empty_answers() -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/runs":
            assert request.url.params["limit"] == "5"
            return httpx.Response(200, json=[{"id": "r1", "trigger": "manual", "state": "running"}])
        return httpx.Response(200)

    client, _ = client_with(answer)
    runs = await client.runs(5)
    assert runs[0].active
    await client.end_pause()
