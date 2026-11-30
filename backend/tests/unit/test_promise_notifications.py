"""
HandleEventNotifications for the promise events: every active user holding
write:production_plan, the planners, gets an in-app notification when a
lot's or a project's promise changed colour, linked to the project.
"""

from datetime import UTC
from datetime import date
from datetime import datetime

from src.modules.fulfillment.domain.events.promise_events import LotPromiseChanged
from src.modules.fulfillment.domain.events.promise_events import ProjectPromiseChanged
from src.modules.platform.application.use_cases.notification.handle_event_notifications import (
    HandleEventNotifications,
)
from src.modules.platform.domain.value_objects.notification_type import NotificationType
from src.modules.platform.domain.value_objects.permission import Permission
from tests.factories import make_user
from tests.unit.fakes import FakeUnitOfWork
from tests.unit.test_delivery_pieces_rejected_notification import FakeNotificationRepository
from tests.unit.test_delivery_pieces_rejected_notification import FakeUserRepositoryWithPermissions
from tests.unit.test_event_notification_handler import FakeEmailNotificationRepository


def _handler(inapp: FakeNotificationRepository) -> HandleEventNotifications:
    planner = make_user(id=1, permissions=[Permission.WRITE_PRODUCTION_PLAN])
    floor = make_user(id=2, permissions=[Permission.MANAGE_PRODUCTION_ORDERS])
    return HandleEventNotifications(
        inapp,
        FakeEmailNotificationRepository(),
        user_repo=FakeUserRepositoryWithPermissions([planner, floor]),
        uow=FakeUnitOfWork(),
    )


async def test_planners_learn_that_a_lot_promise_turned_red() -> None:
    inapp = FakeNotificationRepository()

    await _handler(inapp).execute(
        LotPromiseChanged(
            lot_id=5,
            lot_number="LOT-2026-0005",
            project_id=7,
            project_number="J-7",
            previous_status="green",
            status="red",
            reason="material_date_assumed",
            forecast_finish=datetime(2026, 3, 6, 12, 0, tzinfo=UTC),
            target_date=date(2026, 3, 4),
            estimated=True,
            assumed=True,
        ),
        source_event_id="1-0",
    )

    (notification,) = inapp.saved
    assert notification.user_id == 1
    assert notification.type == NotificationType.PROMISE_CHANGED
    assert notification.project_id == 7
    assert notification.title == "Lot promise red"
    assert "LOT-2026-0005 of project J-7 turned red (was green)" in notification.message
    assert "forecast finish 2026-03-06, target 2026-03-04" in notification.message
    assert "assumed material date" in notification.message


async def test_planners_learn_that_a_project_promise_turned_yellow() -> None:
    inapp = FakeNotificationRepository()

    await _handler(inapp).execute(
        ProjectPromiseChanged(
            project_id=7,
            project_number="J-7",
            previous_status="green",
            status="yellow",
            reason="queue",
            forecast_finish=datetime(2026, 3, 3, 12, 0, tzinfo=UTC),
            target_date=date(2026, 3, 4),
            deciding_lot_number="LOT-2026-0005",
            estimated=False,
            assumed=False,
        ),
        source_event_id="2-0",
    )

    (notification,) = inapp.saved
    assert notification.title == "Project promise yellow"
    assert "set by lot LOT-2026-0005" in notification.message
