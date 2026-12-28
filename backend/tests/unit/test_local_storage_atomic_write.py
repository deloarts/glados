"""
LocalStorageAdapter writes through a partial file and a rename, so a reader or
a backup of the directory never sees half a file.
"""

from pathlib import Path

import pytest

from src.modules.platform.adapters.outbound.external.storage.local_storage import (
    LocalStorageAdapter,
)


def _files(root: Path) -> list[str]:
    return sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())


async def test_upload_leaves_only_the_finished_file(tmp_path: Path) -> None:
    adapter = LocalStorageAdapter(base_dir=str(tmp_path))

    await adapter.upload("a/b.txt", b"content", "text/plain")

    assert _files(tmp_path) == ["a/b.txt"]
    assert (tmp_path / "a/b.txt").read_bytes() == b"content"


async def test_the_final_name_appears_only_through_the_rename(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[tuple[list[str], bytes]] = []
    original = Path.replace

    def record(self: Path, target: Path) -> Path:
        seen.append((_files(tmp_path), self.read_bytes()))
        return original(self, target)

    monkeypatch.setattr(Path, "replace", record)
    adapter = LocalStorageAdapter(base_dir=str(tmp_path))

    await adapter.upload("b.txt", b"content", "text/plain")

    assert seen == [(["b.txt.partial"], b"content")]


async def test_a_failed_write_removes_the_partial_file_and_keeps_the_stored_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    adapter = LocalStorageAdapter(base_dir=str(tmp_path))
    await adapter.upload("b.txt", b"old", "text/plain")

    def fail(_fd: int) -> None:
        raise OSError("disk full")

    monkeypatch.setattr("os.fsync", fail)

    with pytest.raises(OSError, match="disk full"):
        await adapter.upload("b.txt", b"new", "text/plain")

    assert _files(tmp_path) == ["b.txt"]
    assert (tmp_path / "b.txt").read_bytes() == b"old"


async def test_listings_leave_partial_files_out(tmp_path: Path) -> None:
    adapter = LocalStorageAdapter(base_dir=str(tmp_path))
    await adapter.upload("a/b.txt", b"content", "text/plain")
    (tmp_path / "a/c.txt.partial").write_bytes(b"half")

    assert await adapter.list_keys() == ["a/b.txt"]
    assert [o.key for o in await adapter.list_objects("a")] == ["a/b.txt"]
