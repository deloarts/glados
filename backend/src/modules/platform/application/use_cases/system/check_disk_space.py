"""
Measures the disks behind the given paths and alerts via
IMailService.send_disc_space_warning when the fullest is at or above
storage.disk_warning_percent. The paths are "/" and, with local storage, the
folder of the uploaded files, which may lie on a disk of its own. Runs every
15 minutes as an interval job started by MaintenanceScheduler
(system_schedule.py). The space on Ark's own backup volume is not measured
here: Ark reports it.

- `disk_warning_percent == 0` disables the check entirely (the shipped
  default is 90).
- Cooldown: claims `alert:disk_space` for 24h via IReplayGuard.consume_once
  *before* sending, same "claim first" reasoning as NotifyScheduleError. One
  claim covers all paths.
- Entirely non-fatal: a psutil failure, a Redis hiccup, or an SMTP failure
  all end up logged, never raised, since this runs unattended on a scheduler
  tick with nobody to catch an exception.
"""

from collections.abc import Sequence

from anyio import to_thread

from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.mail_service_port import IMailService
from src.modules.platform.ports.outbound.platform_settings_repository import (
    IPlatformSettingsRepository,
)
from src.modules.platform.ports.outbound.replay_guard_port import IReplayGuard
from src.modules.platform.ports.outbound.system_stats_port import ISystemStatsReader

_ALERT_KEY = "alert:disk_space"
_COOLDOWN_TTL_SECONDS = 24 * 60 * 60  # 24h
_BYTES_PER_GB = 1024**3


class CheckDiskSpace:
    def __init__(
        self,
        stats_reader: ISystemStatsReader,
        admin_settings_repo: IPlatformSettingsRepository,
        mail_service: IMailService,
        replay_guard: IReplayGuard,
        paths: Sequence[str] = ("/",),
    ) -> None:
        self._stats_reader = stats_reader
        self._admin_settings = admin_settings_repo
        self._mail = mail_service
        self._replay_guard = replay_guard
        self._paths = tuple(paths)

    async def execute(self) -> None:
        try:
            await self._check()
        except Exception:
            log.error("CheckDiskSpace: failed to check/alert on disk usage.", exc_info=True)

    async def _check(self) -> None:
        storage = await self._admin_settings.get_storage()
        threshold = storage.disk_warning_percent
        if threshold <= 0:
            return  # disabled

        fullest = await self._fullest()
        if fullest is None:
            return
        used, total, path = fullest
        if used / total * 100 < threshold:
            return

        if not await self._replay_guard.consume_once(_ALERT_KEY, _COOLDOWN_TTL_SECONDS):
            log.debug("CheckDiskSpace: already alerted within the last 24h, skipping.")
            return

        await self._mail.send_disc_space_warning(
            round(used / _BYTES_PER_GB, 1), round(total / _BYTES_PER_GB, 1), path
        )

    async def _fullest(self) -> tuple[int, int, str] | None:
        """Used bytes, total bytes and path of the fullest disk, or None when
        no path can be measured. A path that cannot be read is left out."""
        readings: list[tuple[int, int, str]] = []
        for path in self._paths:
            try:
                used, total = await to_thread.run_sync(self._stats_reader.disk_usage, path)
            except OSError as e:
                log.debug("CheckDiskSpace: %r cannot be measured: %s", path, e)
                continue
            if total > 0:
                readings.append((used, total, path))
        return max(readings, key=lambda reading: reading[0] / reading[1], default=None)
