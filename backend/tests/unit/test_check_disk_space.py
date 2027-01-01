"""
Unit tests for CheckDiskSpace: threshold gating, cooldown, and non-fatal
behaviour throughout. A fake stats reader supplies the usage, so the test
never depends on the real filesystem.
"""

from types import SimpleNamespace

import pytest

from src.modules.platform.adapters.outbound.external.schedules.system_schedule import (
    _measured_paths,
)
from src.modules.platform.application.use_cases.system.check_disk_space import CheckDiskSpace
from src.modules.platform.domain.value_objects.storage_provider import StorageProvider
from src.modules.platform.infrastructure.config.settings import cfg


def make_storage(disk_warning_percent: int = 90):
    return SimpleNamespace(disk_warning_percent=disk_warning_percent)


class FakeAdminSettingsRepo:
    def __init__(self, storage) -> None:
        self._storage = storage

    async def get_storage(self):
        return self._storage


class FakeStatsReader:
    def __init__(self, usage: dict[str, tuple[int, int]]) -> None:
        self._usage = usage

    def disk_usage(self, path: str) -> tuple[int, int]:
        return self._usage[path]

    def read(self):  # pragma: no cover - not used by CheckDiskSpace
        raise NotImplementedError


class FakeMailService:
    def __init__(self) -> None:
        self.sent: list[tuple[float, float, str]] = []

    async def send_disc_space_warning(self, used_gb: float, total_gb: float, path: str) -> None:
        self.sent.append((used_gb, total_gb, path))


class FakeReplayGuard:
    def __init__(self, *, claims: bool = True) -> None:
        self.claims = claims
        self.calls: list[tuple[str, int]] = []

    async def consume_once(self, key: str, ttl_seconds: int) -> bool:
        self.calls.append((key, ttl_seconds))
        return self.claims


class TestBelowThreshold:
    async def test_no_send_when_usage_is_below_the_threshold(self):
        storage = make_storage(disk_warning_percent=90)
        stats = FakeStatsReader({"/": (50 * 1024**3, 100 * 1024**3)})  # 50%
        mail = FakeMailService()

        await CheckDiskSpace(
            stats, FakeAdminSettingsRepo(storage), mail, FakeReplayGuard()
        ).execute()

        assert mail.sent == []


class TestAtOrAboveThreshold:
    async def test_sends_when_usage_is_at_or_above_the_threshold(self):
        storage = make_storage(disk_warning_percent=90)
        stats = FakeStatsReader({"/": (95 * 1024**3, 100 * 1024**3)})  # 95%
        mail = FakeMailService()

        await CheckDiskSpace(
            stats, FakeAdminSettingsRepo(storage), mail, FakeReplayGuard()
        ).execute()

        assert mail.sent == [(95.0, 100.0, "/")]


class TestThresholdZeroDisables:
    async def test_zero_percent_threshold_disables_the_check_entirely(self):
        storage = make_storage(disk_warning_percent=0)
        stats = FakeStatsReader({"/": (99 * 1024**3, 100 * 1024**3)})
        mail = FakeMailService()

        await CheckDiskSpace(
            stats, FakeAdminSettingsRepo(storage), mail, FakeReplayGuard()
        ).execute()

        assert mail.sent == []


class TestCooldown:
    async def test_a_second_check_within_the_cooldown_does_not_resend(self):
        storage = make_storage(disk_warning_percent=90)
        stats = FakeStatsReader({"/": (95 * 1024**3, 100 * 1024**3)})
        mail = FakeMailService()
        guard = FakeReplayGuard(claims=False)

        await CheckDiskSpace(stats, FakeAdminSettingsRepo(storage), mail, guard).execute()

        assert mail.sent == []
        assert guard.calls == [("alert:disk_space", 24 * 60 * 60)]

    async def test_below_threshold_never_even_consults_the_guard(self):
        storage = make_storage(disk_warning_percent=90)
        stats = FakeStatsReader({"/": (10 * 1024**3, 100 * 1024**3)})
        guard = FakeReplayGuard()

        await CheckDiskSpace(
            stats, FakeAdminSettingsRepo(storage), FakeMailService(), guard
        ).execute()

        assert guard.calls == []


class TestNonFatal:
    async def test_a_stat_failure_is_swallowed_not_raised(self):
        # The fake reader knows no usage, so reading "/" raises.
        storage = make_storage(disk_warning_percent=90)
        mail = FakeMailService()

        await CheckDiskSpace(
            FakeStatsReader({}), FakeAdminSettingsRepo(storage), mail, FakeReplayGuard()
        ).execute()  # must not raise

        assert mail.sent == []

    async def test_a_totally_unexpected_exception_is_swallowed(self):
        class ExplodingRepo:
            async def get_storage(self):
                raise RuntimeError("db exploded")

        mail = FakeMailService()

        await CheckDiskSpace(
            FakeStatsReader({}), ExplodingRepo(), mail, FakeReplayGuard()
        ).execute()  # must not raise

        assert mail.sent == []


class TestSeveralPaths:
    async def test_the_fuller_of_two_paths_is_reported_with_its_path(self):
        stats = FakeStatsReader(
            {"/": (91 * 1024**3, 100 * 1024**3), "/media": (194 * 1024**3, 200 * 1024**3)}
        )
        mail = FakeMailService()

        await CheckDiskSpace(
            stats,
            FakeAdminSettingsRepo(make_storage()),
            mail,
            FakeReplayGuard(),
            paths=("/", "/media"),
        ).execute()

        assert mail.sent == [(194.0, 200.0, "/media")]

    async def test_a_path_that_cannot_be_read_is_left_out(self):
        class MissingFolder(FakeStatsReader):
            def disk_usage(self, path: str) -> tuple[int, int]:
                if path == "/media":
                    raise FileNotFoundError(path)
                return super().disk_usage(path)

        mail = FakeMailService()

        await CheckDiskSpace(
            MissingFolder({"/": (95 * 1024**3, 100 * 1024**3)}),
            FakeAdminSettingsRepo(make_storage()),
            mail,
            FakeReplayGuard(),
            paths=("/media", "/"),
        ).execute()

        assert mail.sent == [(95.0, 100.0, "/")]


@pytest.mark.parametrize(
    ("provider", "enabled", "measures_uploads"),
    [("local", True, True), ("local", False, False), ("s3", True, False)],
)
def test_the_upload_folder_is_measured_with_local_storage_only(provider, enabled, measures_uploads):
    storage = SimpleNamespace(provider=StorageProvider(provider), enabled=enabled)

    paths = _measured_paths(storage)

    assert paths == (("/", cfg.storage.local_dir) if measures_uploads else ("/",))
