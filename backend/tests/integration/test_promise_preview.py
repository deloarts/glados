"""
The promise preview an Auto-Plan draft shows: what the lot and project
promises would say after a scheduler run, against what they say now, read
like the refresh after a walk but without saving a row or signalling a
change.
"""

from datetime import UTC
from datetime import date
from datetime import datetime
from datetime import timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.fulfillment.adapters.inbound.api.deps.production import build_refresh_promises
from src.modules.fulfillment.domain.value_objects.promise_status import PromiseStatus
from src.shared_kernel.domain.services.clock import as_utc
from tests.integration.test_lot_promise import MONDAY
from tests.integration.test_lot_promise import ZONE
from tests.integration.test_lot_promise import _events
from tests.integration.test_lot_promise import _lot_row
from tests.integration.test_lot_promise import _lot_with_order
from tests.integration.test_lot_promise import _outcome
from tests.integration.test_lot_promise import _project

pytestmark = pytest.mark.usefixtures("allow_lifecycle_drift")

TARGET = date(2026, 3, 4)
LATE = datetime(2026, 3, 6, 12, 0, tzinfo=ZONE).astimezone(UTC)


async def test_the_preview_shows_a_promise_turning_without_saving_it(db: AsyncSession) -> None:
    project = await _project(db, made=TARGET)
    lot_id, order_id = await _lot_with_order(db, project, target=TARGET)
    on_time = MONDAY + timedelta(hours=2)
    await build_refresh_promises(db).execute(_outcome(order_id, on_time))

    preview = await build_refresh_promises(db).preview(
        _outcome(order_id, LATE, MONDAY + timedelta(hours=1))
    )

    [lot] = preview.lots
    assert (lot.id, lot.before_status, lot.after_status, lot.turns) == (
        lot_id,
        PromiseStatus.GREEN,
        PromiseStatus.RED,
        True,
    )
    assert lot.before_finish is not None and as_utc(lot.before_finish) == on_time
    assert lot.after_finish == LATE
    [project_change] = preview.projects
    assert (project_change.id, project_change.after_status) == (project.id, PromiseStatus.RED)
    row = await _lot_row(db, lot_id)
    assert (row.status, row.pending_status) == (PromiseStatus.GREEN, None)
    assert not await _events(db, "LotPromiseChanged")


async def test_a_lot_change_names_its_project_and_a_project_change_none(
    db: AsyncSession,
) -> None:
    project = await _project(db, made=TARGET)
    _, order_id = await _lot_with_order(db, project, target=TARGET)
    await build_refresh_promises(db).execute(_outcome(order_id, MONDAY + timedelta(hours=2)))

    preview = await build_refresh_promises(db).preview(
        _outcome(order_id, LATE, MONDAY + timedelta(hours=1))
    )

    [lot] = preview.lots
    [project_change] = preview.projects
    assert (lot.project_number, project_change.project_number) == (project.project_number, None)


async def test_the_preview_leaves_out_what_does_not_change(db: AsyncSession) -> None:
    project = await _project(db)
    _lot_id, order_id = await _lot_with_order(db, project)
    end = MONDAY + timedelta(hours=2)
    await build_refresh_promises(db).execute(_outcome(order_id, end))

    preview = await build_refresh_promises(db).preview(_outcome(order_id, end))

    assert (preview.lots, preview.projects) == ([], [])
