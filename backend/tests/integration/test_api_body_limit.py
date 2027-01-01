"""
The body limits on the real app. A route that takes a file raises the small
limit of the app in its decorator, and nothing but a failed upload would show
that one forgot to, so every operation the OpenAPI snapshots document is asked
here with a declared body between the two limits.
"""

import json
import re
from pathlib import Path

import pytest
from starlette.types import Message

from src.bootstrap.main import app
from src.modules.platform.const import MAX_JSON_BODY_BYTES
from src.modules.platform.const import MAX_UPLOAD_BYTES

SNAPSHOTS = Path(__file__).resolve().parents[2] / "openapi"


def _operations_with_a_body() -> dict[tuple[str, str], bool]:
    """Every documented operation that takes a body, and whether it takes a
    file."""
    found = {}
    for snapshot in SNAPSHOTS.glob("*.json"):
        for path, operations in json.loads(snapshot.read_text())["paths"].items():
            for method, operation in operations.items():
                content = operation.get("requestBody", {}).get("content")
                if content:
                    found[method.upper(), path] = "multipart/form-data" in content
    return found


OPERATIONS = _operations_with_a_body()


async def _status(method: str, path: str, declared: int, content_type: str) -> int:
    """The answer to a request that declares a body of `declared` bytes and
    sends none, without a session."""
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "root_path": "",
        "query_string": b"",
        "headers": [
            (b"host", b"test"),
            (b"content-type", content_type.encode()),
            (b"content-length", str(declared).encode()),
        ],
        "client": ("testclient", 1),
        "server": ("test", 80),
        "app": app,
    }
    status = 0

    async def receive() -> Message:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: Message) -> None:
        nonlocal status
        if message["type"] == "http.response.start":
            status = message["status"]

    await app(scope, receive, send)
    return status


async def _wrong(*, uploads: bool, declared: int, refused: bool) -> list[str]:
    content_type = "multipart/form-data; boundary=x" if uploads else "application/json"
    wrong = []
    for (method, path), takes_file in OPERATIONS.items():
        if takes_file is not uploads:
            continue
        status = await _status(method, re.sub(r"\{[^}]+\}", "1", path), declared, content_type)
        if (status == 413) is not refused:
            wrong.append(f"{method} {path}: {status}")
    return wrong


async def test_every_route_with_a_file_takes_more_than_the_small_limit() -> None:
    assert sum(OPERATIONS.values()) > 20
    # Just above, because the smallest pictures have a limit of their own.
    assert await _wrong(uploads=True, declared=MAX_JSON_BODY_BYTES + 1, refused=False) == []


async def test_every_route_with_a_file_refuses_more_than_any_file_needs() -> None:
    assert await _wrong(uploads=True, declared=MAX_UPLOAD_BYTES + 1, refused=True) == []


async def test_every_other_route_refuses_more_than_the_small_limit() -> None:
    assert await _wrong(uploads=False, declared=MAX_JSON_BODY_BYTES + 1, refused=True) == []


@pytest.mark.parametrize("declared", [True, False])
async def test_a_refusal_is_an_ordinary_answer(auth_client, glados_caplog, declared) -> None:
    """It passes through every layer, so it has a request id and the security
    headers and is not logged as a crash. Without a declared size the bytes
    are counted while they arrive."""

    async def chunks():
        for _ in range(5):
            yield b" " * (MAX_JSON_BODY_BYTES // 4)

    client = await auth_client()
    response = await client.put(
        "/api/v1/web/users/me",
        content=b" " * (MAX_JSON_BODY_BYTES + 1) if declared else chunks(),
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 413
    assert response.headers["X-Request-ID"]
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert "Unhandled exception" not in glados_caplog.text


async def test_a_request_without_a_body_reaches_its_route(auth_client) -> None:
    client = await auth_client()
    response = await client.post("/api/v1/auth/logout", headers={"X-Requested-With": "glados"})
    assert response.status_code == 200
