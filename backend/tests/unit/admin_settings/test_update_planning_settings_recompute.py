"""
A change of the planning settings requests a recompute while the old or the
new scheduler mode is experimental: a switch of the mode dates with the
other scheduler at once, and the engine reads the other settings. In the
current and the shadow mode nothing the walk reads changes, so no
recompute is requested.
"""

from dataclasses import replace

import pytest

from src.modules.fulfillment.application.dto.admin_settings_dto.planning import (
    UpdatePlanningSettingsCommand,
)
from src.modules.fulfillment.application.use_cases.admin_settings.update_planning_settings import (
    UpdatePlanningSettings,
)
from src.modules.fulfillment.domain.value_objects.plan_kind import SchedulerMode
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
    ("stored", "command", "expected"),
    [
        (SchedulerMode.CURRENT, UpdatePlanningSettingsCommand(plan_with_people=False), 0),
        (
            SchedulerMode.CURRENT,
            UpdatePlanningSettingsCommand(scheduler_mode=SchedulerMode.SHADOW),
            0,
        ),
        (SchedulerMode.EXPERIMENTAL, UpdatePlanningSettingsCommand(plan_with_people=False), 1),
        (
            SchedulerMode.EXPERIMENTAL,
            UpdatePlanningSettingsCommand(scheduler_mode=SchedulerMode.CURRENT),
            1,
        ),
    ],
)
async def test_a_change_requests_a_recompute_while_a_mode_is_experimental(
    stored: SchedulerMode, command: UpdatePlanningSettingsCommand, expected: int
) -> None:
    repo = FakeAdminSettingsRepository()
    repo.planning = replace(repo.planning, scheduler_mode=stored)
    recompute = CountingRecompute()

    saved = await UpdatePlanningSettings(
        repo,  # type: ignore[arg-type]
        uow=FakeUnitOfWork(),  # type: ignore[arg-type]
        recompute_schedule=recompute,
    ).execute(ACTOR, command)

    assert recompute.calls == expected
    if command.plan_with_people is not None:
        assert saved.plan_with_people is command.plan_with_people
