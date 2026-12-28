"""
The backups through Ark, the backup sidecar: its state, its settings, the
recent runs and the backups, and the runs an admin starts. There is no download
and no restore here; a restore runs in Ark's own restore service
(docs/OPERATIONS.md). Reads require read:settings, writes write:settings.
"""

from typing import Annotated

from fastapi import Depends
from fastapi import Path
from fastapi import status
from fastapi.routing import APIRouter

from src.modules.platform.adapters.inbound.api.auth_deps import get_current_active_user
from src.modules.platform.adapters.inbound.api.deps.ark import get_accept_source_shrink_use_case
from src.modules.platform.adapters.inbound.api.deps.ark import get_backup_overview_use_case
from src.modules.platform.adapters.inbound.api.deps.ark import get_backup_run_use_case
from src.modules.platform.adapters.inbound.api.deps.ark import get_start_backup_run_use_case
from src.modules.platform.adapters.inbound.api.deps.ark import get_test_backup_cloud_use_case
from src.modules.platform.adapters.inbound.api.deps.ark import get_update_backup_config_use_case
from src.modules.platform.adapters.inbound.api.schemas.admin_settings_schema.backup import (
    StartBackupRunRequest,
)
from src.modules.platform.adapters.inbound.api.schemas.admin_settings_schema.backup import (
    UpdateBackupConfigRequest,
)
from src.modules.platform.application.dto.backup_dto import ArkCloudTestResult
from src.modules.platform.application.dto.backup_dto import ArkRunResult
from src.modules.platform.application.dto.backup_dto import BackupConfigResult
from src.modules.platform.application.dto.backup_dto import BackupOverviewResult
from src.modules.platform.application.dto.backup_dto import UpdateBackupConfigCommand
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
from src.modules.platform.domain.entities.user import User

router = APIRouter()

# Ark's own patterns: a run id is its start time, a source id [a-z0-9-].
RunId = Annotated[str, Path(pattern=r"^[0-9TZ:-]{1,40}$")]
SourceId = Annotated[str, Path(pattern=r"^[a-z0-9-]{1,32}$")]


@router.get("/backups", response_model=BackupOverviewResult)
async def get_backup_overview(
    actor: User = Depends(get_current_active_user),
    use_case: GetBackupOverview = Depends(get_backup_overview_use_case),
) -> BackupOverviewResult:
    """Ark's state, settings, sources, recent runs and backups. Only
    `enabled: false` on a server without Ark."""
    return await use_case.execute(actor=actor)


@router.put("/backups/config", response_model=BackupConfigResult)
async def update_backup_config(
    body: UpdateBackupConfigRequest,
    actor: User = Depends(get_current_active_user),
    use_case: UpdateBackupConfig = Depends(get_update_backup_config_use_case),
) -> BackupConfigResult:
    """Change the backup hour, the retention and the day of the restore test."""
    cmd = UpdateBackupConfigCommand(**body.model_dump())
    return await use_case.execute(actor=actor, cmd=cmd)


@router.post("/backups/runs", response_model=ArkRunResult, status_code=status.HTTP_202_ACCEPTED)
async def start_backup_run(
    body: StartBackupRunRequest,
    actor: User = Depends(get_current_active_user),
    use_case: StartBackupRun = Depends(get_start_backup_run_use_case),
) -> ArkRunResult:
    """Start a backup, a restore test or a verification. 409 while another
    run works or the backups are paused."""
    return await use_case.execute(actor=actor, trigger=body.trigger)


@router.get("/backups/runs/{run_id}", response_model=ArkRunResult)
async def get_backup_run(
    run_id: RunId,
    actor: User = Depends(get_current_active_user),
    use_case: GetBackupRun = Depends(get_backup_run_use_case),
) -> ArkRunResult:
    """One run with its progress."""
    return await use_case.execute(actor=actor, run_id=run_id)


@router.post("/backups/sources/{source_id}/accept-shrink", status_code=status.HTTP_204_NO_CONTENT)
async def accept_source_shrink(
    source_id: SourceId,
    actor: User = Depends(get_current_active_user),
    use_case: AcceptSourceShrink = Depends(get_accept_source_shrink_use_case),
) -> None:
    """Confirm that a source holds far fewer files on purpose."""
    await use_case.execute(actor=actor, source_id=source_id)


@router.post("/backups/cloud/test", response_model=ArkCloudTestResult)
async def test_backup_cloud(
    actor: User = Depends(get_current_active_user),
    use_case: TestBackupCloud = Depends(get_test_backup_cloud_use_case),
) -> ArkCloudTestResult:
    """Check that Ark can write to its cloud bucket."""
    return await use_case.execute(actor=actor)
