"""
Every change of the planning settings requests a recompute, since the engine
reads them.
"""

import pytest

from src.modules.fulfillment.application.dto.admin_settings_dto.planning import (
    UpdatePlanningSettingsCommand,
)
from src.modules.fulfillment.application.use_cases.admin_settings.update_planning_settings import (
    UpdatePlanningSettings,
)
from src.modules.platform.domain.value_objects.permission import Permission
from tests.factories import make_user
from tests.unit.admin_settings.fakes import FakeAdminSettingsRepository
from tests.unit.fakes import FakeUnitOfWork

ACTOR = make_user(permissions=[Permission.WRITE_SETTINGS])


class CountingRecompute:
    def __init__(self) -> None:
        self.calls = 0

    async def execute_all(self) -> object:
        self.calls += 1
        return None


@pytest.mark.parametrize(
    "command",
    [
        UpdatePlanningSettingsCommand(plan_with_people=False),
        UpdatePlanningSettingsCommand(commit_horizon_working_days=3),
    ],
)
async def test_a_change_requests_a_recompute(command: UpdatePlanningSettingsCommand) -> None:
    recompute = CountingRecompute()

    saved = await UpdatePlanningSettings(
        FakeAdminSettingsRepository(),  # type: ignore[arg-type]
        uow=FakeUnitOfWork(),  # type: ignore[arg-type]
        recompute_schedule=recompute,
    ).execute(ACTOR, command)

    assert recompute.calls == 1
    if command.plan_with_people is not None:
        assert saved.plan_with_people is command.plan_with_people
