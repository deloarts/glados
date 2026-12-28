"""Use case factories of the backups through Ark."""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.platform.adapters.inbound.api.deps.database import get_db
from src.modules.platform.adapters.inbound.api.deps.database import get_unit_of_work
from src.modules.platform.adapters.inbound.api.deps.repositories import get_platform_settings_repo
from src.modules.platform.adapters.outbound.external.ark.factory import create_ark_client
from src.modules.platform.adapters.outbound.persistence.backup_state import (
    SqlAlchemyBackupConfigMirror,
)
from src.modules.platform.application.use_cases.backup.accept_source_shrink import (
    AcceptSourceShrink,
)
from src.modules.platform.application.use_cases.backup.get_backup_overview import GetBackupOverview
from src.modules.platform.application.use_cases.backup.get_backup_run import GetBackupRun
from src.modules.platform.application.use_cases.backup.start_backup_run import StartBackupRun
from src.modules.platform.application.use_cases.backup.test_backup_cloud import TestBackupCloud
from src.modules.platform.application.use_cases.backup.update_backup_config import (
    UpdateBackupConfig,
)
from src.modules.platform.ports.outbound.ark_client_port import IArkClient
from src.modules.platform.ports.outbound.backup_sources_port import IBackupConfigMirror
from src.modules.platform.ports.outbound.platform_settings_repository import (
    IPlatformSettingsRepository,
)
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork


def get_ark_client() -> IArkClient | None:
    """None without ARK_URL."""
    return create_ark_client()


def get_backup_config_mirror(
    db: AsyncSession = Depends(get_db, scope="function"),
) -> IBackupConfigMirror:
    return SqlAlchemyBackupConfigMirror(db)


def get_backup_overview_use_case(
    ark: IArkClient | None = Depends(get_ark_client),
    uow: IUnitOfWork = Depends(get_unit_of_work),
) -> GetBackupOverview:
    return GetBackupOverview(ark, uow=uow)


def get_update_backup_config_use_case(
    ark: IArkClient | None = Depends(get_ark_client),
    mirror: IBackupConfigMirror = Depends(get_backup_config_mirror),
    settings_repo: IPlatformSettingsRepository = Depends(get_platform_settings_repo),
    uow: IUnitOfWork = Depends(get_unit_of_work),
) -> UpdateBackupConfig:
    return UpdateBackupConfig(ark, mirror, settings_repo, uow=uow)


def get_start_backup_run_use_case(
    ark: IArkClient | None = Depends(get_ark_client),
    uow: IUnitOfWork = Depends(get_unit_of_work),
) -> StartBackupRun:
    return StartBackupRun(ark, uow=uow)


def get_backup_run_use_case(
    ark: IArkClient | None = Depends(get_ark_client),
    uow: IUnitOfWork = Depends(get_unit_of_work),
) -> GetBackupRun:
    return GetBackupRun(ark, uow=uow)


def get_accept_source_shrink_use_case(
    ark: IArkClient | None = Depends(get_ark_client),
    settings_repo: IPlatformSettingsRepository = Depends(get_platform_settings_repo),
    uow: IUnitOfWork = Depends(get_unit_of_work),
) -> AcceptSourceShrink:
    return AcceptSourceShrink(ark, settings_repo, uow=uow)


def get_test_backup_cloud_use_case(
    ark: IArkClient | None = Depends(get_ark_client),
    uow: IUnitOfWork = Depends(get_unit_of_work),
) -> TestBackupCloud:
    return TestBackupCloud(ark, uow=uow)
