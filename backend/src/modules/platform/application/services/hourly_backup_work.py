"""
The hourly work: confirm the sources, configure a new Ark, keep the copy of
its settings current and check for problems.

Every backend process runs it (schedules/ark_schedule.py), and the first one
each hour does the work.
"""

from src.modules.platform.application.services.backup_alerts import BackupAlerts
from src.modules.platform.application.services.backup_sources import SourceSync
from src.modules.platform.domain.entities.ark import RESTORED_STATES
from src.modules.platform.domain.entities.ark import ArkError
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.ark_client_port import IArkClient
from src.modules.platform.ports.outbound.backup_sources_port import IBackupConfigMirror


class HourlyBackupWork:
    def __init__(
        self,
        ark: IArkClient,
        sync: SourceSync,
        alerts: BackupAlerts,
        mirror: IBackupConfigMirror,
    ) -> None:
        self._ark = ark
        self._mirror = mirror
        self._sync = sync
        self._alerts = alerts

    async def configure(self) -> bool:
        """Sends Ark the configuration kept in the database when Ark has none
        yet or a restore has just brought that copy back.

        Ark keeps its settings in its own state, which a restore does not
        touch, while the restored database holds the settings as they were
        when the backup was taken. As with the source list, what the restore
        brought back wins, so a server rebuilt from a backup gets the schedule
        and retention the administrator had chosen, once per restore. A new Ark
        reports `not_configured` as an error until an app sent a
        configuration; without a copy in the database the app confirms Ark's
        defaults as its own.

        Returns False when Ark refused or did not answer.
        """
        try:
            status = await self._ark.status()
            stored = await self._mirror.stored()
            restore = status.last_restore
            if (
                stored is not None
                and restore is not None
                and restore.started
                and restore.state in RESTORED_STATES
                and stored.restore_seen != restore.started
            ):
                await self._ark.put_config(stored.config)
                await self._mirror.mark_restore(restore.started)
                log.info("Sent Ark the configuration of the restored database")
                return True
            if status.configured:
                return True
            await self._ark.put_config(stored.config if stored else await self._ark.get_config())
            log.info("Sent Ark its first configuration")
        except ArkError as exc:
            log.warning("Could not configure Ark: %s", exc.code)
            return False
        return True

    async def mirror_config(self) -> None:
        """Copies Ark's settings into the database, so a backup carries them."""
        try:
            await self._mirror.save(await self._ark.get_config())
        except ArkError as exc:
            log.warning("Could not read Ark's settings: %s", exc.code)

    async def sync_config(self) -> None:
        """Configures Ark, then copies its settings into the database.

        The copy waits until Ark has been configured. After a restore it is
        the only place that still holds the administrator's settings, and
        copying Ark's own over it would lose them. The next turn tries again.
        """
        if await self.configure():
            await self.mirror_config()

    async def run(self) -> None:
        """One turn; does nothing when another process took it."""
        if not await self._alerts.claim():
            return
        try:
            await self._sync.send()
        except ArkError as exc:
            log.warning("Could not send the sources to Ark: %s", exc.code)
        await self.sync_config()
        await self._alerts.check()
