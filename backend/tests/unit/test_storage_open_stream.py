"""
Chunked reads through IStoragePort.open_stream: every adapter yields the
object in chunks with its size and content type, and closes the underlying
handle whether the consumer reads to the end or stops early.
"""

from types import SimpleNamespace

import pytest
from botocore.exceptions import ClientError

from src.modules.platform.adapters.outbound.external.storage.local_storage import (
    LocalStorageAdapter,
)
from src.modules.platform.adapters.outbound.external.storage.s3_storage import S3StorageAdapter
from src.modules.platform.domain.exceptions import StoragePathError
from src.modules.platform.domain.exceptions import StoredFileNotFoundError


@pytest.fixture(autouse=True)
def small_chunks(monkeypatch: pytest.MonkeyPatch) -> None:
    for module in ("local_storage", "s3_storage"):
        monkeypatch.setattr(
            f"src.modules.platform.adapters.outbound.external.storage.{module}.CHUNK_SIZE",
            4,
            raising=True,
        )


async def _read_all(stream) -> list[bytes]:
    return [chunk async for chunk in stream.chunks]


async def test_local_stream_yields_chunks_with_size_and_type(tmp_path) -> None:
    (tmp_path / "db").mkdir()
    (tmp_path / "db" / "dump.sql.gz").write_bytes(b"0123456789")
    adapter = LocalStorageAdapter(base_dir=str(tmp_path))

    stream = await adapter.open_stream("db/dump.sql.gz")

    assert stream.size == 10
    assert stream.content_type == "application/sql"
    assert await _read_all(stream) == [b"0123", b"4567", b"89"]


async def test_local_stream_of_a_missing_key_raises_before_streaming(tmp_path) -> None:
    adapter = LocalStorageAdapter(base_dir=str(tmp_path))

    with pytest.raises(StoredFileNotFoundError):
        await adapter.open_stream("db/missing.sql.gz")


async def test_local_download_of_a_missing_key_names_it_in_the_log_only(
    tmp_path, glados_caplog: pytest.LogCaptureFixture
) -> None:
    adapter = LocalStorageAdapter(base_dir=str(tmp_path))

    with pytest.raises(StoredFileNotFoundError) as raised:
        await adapter.download("public/missing.png")

    assert "public/missing.png" not in str(raised.value)
    assert "public/missing.png" in glados_caplog.text


async def test_local_stream_keeps_path_containment(tmp_path) -> None:
    adapter = LocalStorageAdapter(base_dir=str(tmp_path / "media"))

    with pytest.raises(StoragePathError):
        await adapter.open_stream("../.env")


class _Body:
    def __init__(self, data: bytes) -> None:
        self._data = data
        self.closed = False

    def read(self, size: int) -> bytes:
        chunk, self._data = self._data[:size], self._data[size:]
        return chunk

    def close(self) -> None:
        self.closed = True


def _s3_adapter(body: _Body) -> S3StorageAdapter:
    adapter = object.__new__(S3StorageAdapter)
    adapter._bucket = "bucket"  # type: ignore[attr-defined]
    adapter._client = SimpleNamespace(  # type: ignore[attr-defined]
        get_object=lambda Bucket, Key: {
            "Body": body,
            "ContentType": "application/gzip",
            "ContentLength": 6,
        }
    )
    return adapter


async def test_s3_stream_reads_the_body_in_chunks_and_closes_it() -> None:
    body = _Body(b"abcdef")

    stream = await _s3_adapter(body).open_stream("db/x.gz")

    assert (stream.size, stream.content_type) == (6, "application/gzip")
    assert await _read_all(stream) == [b"abcd", b"ef"]
    assert body.closed


async def test_s3_stream_closes_the_body_when_the_consumer_stops_early() -> None:
    body = _Body(b"abcdefgh")
    stream = await _s3_adapter(body).open_stream("db/x.gz")

    async for _chunk in stream.chunks:
        break
    await stream.chunks.aclose()  # type: ignore[attr-defined]

    assert body.closed


def _refusing_s3_adapter(code: str) -> S3StorageAdapter:
    def get_object(Bucket: str, Key: str) -> None:
        raise ClientError({"Error": {"Code": code, "Message": ""}}, "GetObject")

    adapter = object.__new__(S3StorageAdapter)
    adapter._bucket = "bucket"  # type: ignore[attr-defined]
    adapter._client = SimpleNamespace(get_object=get_object)  # type: ignore[attr-defined]
    return adapter


@pytest.mark.parametrize("method", ["download", "open_stream"])
async def test_s3_reports_a_missing_key_as_a_missing_file(method: str) -> None:
    with pytest.raises(StoredFileNotFoundError):
        await getattr(_refusing_s3_adapter("NoSuchKey"), method)("db/x.gz")


@pytest.mark.parametrize("code", ["NoSuchBucket", "AccessDenied"])
async def test_s3_keeps_every_other_refusal(code: str) -> None:
    with pytest.raises(ClientError):
        await _refusing_s3_adapter(code).download("db/x.gz")
