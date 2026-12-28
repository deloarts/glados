"""
Measures disk usage on "/" and alerts via IMailService.send_disc_space_warning
when it is at or above storage.disk_warning_percent. Runs every 15 minutes as
an interval job started by MaintenanceScheduler (system_schedule.py). The
space on Ark's own backup volume is not measured here: Ark reports it.

- `disk_warning_percent == 0` disables the check entirely (the shipped
  default is 90).
- Cooldown: claims `alert:disk_space` for 24h via IReplayGuard.consume_once
  *before* sending, same "claim first" reasoning as NotifyScheduleError.
- Entirely non-fatal: a psutil failure, a Redis hiccup, or an SMTP failure
  all end up logged, never raised, since this runs unattended on a scheduler
  tick with nobody to catch an exception.
"""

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
    ) -> None:
        self._stats_reader = stats_reader
        self._admin_settings = admin_settings_repo
        self._mail = mail_service
        self._replay_guard = replay_guard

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

        used, total = self._stats_reader.disk_usage("/")
        if total <= 0 or used / total * 100 < threshold:
            return

        if not await self._replay_guard.consume_once(_ALERT_KEY, _COOLDOWN_TTL_SECONDS):
            log.debug("CheckDiskSpace: already alerted within the last 24h, skipping.")
            return

        await self._mail.send_disc_space_warning(
            round(used / _BYTES_PER_GB, 1), round(total / _BYTES_PER_GB, 1)
        )
