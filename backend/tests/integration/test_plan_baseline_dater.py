"""
The baseline is stamped with the scheduler whose dates it keeps: the one the
last successful recompute recorded, or, while none is recorded, the one the
scheduler mode dates with.
"""

from dataclasses import replace
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.fulfillment.adapters.inbound.api.deps.production import build_record_plan_baseline
from src.modules.fulfillment.adapters.inbound.api.deps.repositories import (
    get_fulfillment_settings_repo,
)
from src.modules.fulfillment.domain.entities.production_plan import FORWARD_WALK_ENGINE
from src.modules.fulfillment.domain.services.scheduling.engine import CONSTRUCTIVE_ENGINE
from src.modules.fulfillment.domain.value_objects.plan_kind import SchedulerMode
from src.modules.platform.const import SERVER_DEFAULT_TIMEZONE

MORNING = datetime(2026, 3, 5, 6, 0, tzinfo=ZoneInfo(SERVER_DEFAULT_TIMEZONE))


class DaterRecord:
    def __init__(self, recorded: str | None) -> None:
        self.recorded = recorded

    async def record_dated_by(self, dated_by: str) -> None:
        self.recorded = dated_by

    async def dated_by(self) -> str | None:
        return self.recorded


@pytest.mark.parametrize(
    ("recorded", "mode", "stamp"),
    [
        ("engine", SchedulerMode.CURRENT, (SchedulerMode.EXPERIMENTAL, CONSTRUCTIVE_ENGINE)),
        ("walk", SchedulerMode.EXPERIMENTAL, (SchedulerMode.CURRENT, FORWARD_WALK_ENGINE)),
        (None, SchedulerMode.EXPERIMENTAL, (SchedulerMode.EXPERIMENTAL, CONSTRUCTIVE_ENGINE)),
        (None, SchedulerMode.SHADOW, (SchedulerMode.CURRENT, FORWARD_WALK_ENGINE)),
    ],
)
async def test_the_baseline_names_the_scheduler_of_the_last_recompute(
    db: AsyncSession, recorded: str | None, mode: SchedulerMode, stamp: tuple[SchedulerMode, str]
) -> None:
    settings = get_fulfillment_settings_repo(db)
    await settings.save_planning(replace(await settings.get_planning(), scheduler_mode=mode))
    await db.commit()
    baseline = build_record_plan_baseline(db)
    baseline._dater_record = DaterRecord(recorded)

    plan = await baseline.execute(now=MORNING)

    assert plan is not None
    assert (plan.scheduler_mode, plan.engine) == stamp
