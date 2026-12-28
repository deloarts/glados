"""
Builds the parts that talk to Ark from the env. Without ARK_URL there is no
client, and with it no source list, no hourly work and no backup.
"""

from src.modules.platform.adapters.outbound.external.ark.alert_notifier import MailAlertNotifier
from src.modules.platform.adapters.outbound.external.ark.ark_http import HttpArkClient
from src.modules.platform.adapters.outbound.external.ark.sources import ArkSourceProvider
from src.modules.platform.adapters.outbound.persistence.backup_state import SqlAlchemyAlertLog
from src.modules.platform.adapters.outbound.persistence.backup_state import (
    SqlAlchemySourceGeneration,
)
from src.modules.platform.adapters.outbound.persistence.backup_state import (
    StandaloneBackupConfigMirror,
)
from src.modules.platform.adapters.outbound.persistence.session import SessionLocal
from src.modules.platform.application.services.backup_alerts import BackupAlerts
from src.modules.platform.application.services.backup_sources import SourceSync
from src.modules.platform.application.services.hourly_backup_work import HourlyBackupWork
from src.modules.platform.infrastructure.config.settings import cfg
from src.modules.platform.ports.outbound.ark_client_port import IArkClient
from src.shared_kernel.domain.services.clock import now_utc


def create_ark_client() -> IArkClient | None:
    ark = cfg.ark
    return HttpArkClient(ark.url, ark.token or "") if ark.enabled else None


def create_source_sync(ark: IArkClient) -> SourceSync:
    return SourceSync(
        ark,
        ArkSourceProvider(SessionLocal, cfg.storage),
        SqlAlchemySourceGeneration(SessionLocal),
        # Keys the stored fingerprint. A rotated key only sends the list once
        # more under a new generation.
        key=cfg.security.secret_key_persistent.encode(),
    )


def create_hourly_backup_work(ark: IArkClient) -> HourlyBackupWork:
    return HourlyBackupWork(
        ark,
        create_source_sync(ark),
        BackupAlerts(
            ark, SqlAlchemyAlertLog(SessionLocal), MailAlertNotifier(SessionLocal), now_utc
        ),
        StandaloneBackupConfigMirror(SessionLocal),
    )
