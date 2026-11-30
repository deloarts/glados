"""
Who learns that a lot's or a project's promise changed colour: the planners,
everyone holding write:production_plan, in the app only. Mail reaches them
only through the morning digest. Registered at startup through
src/bootstrap/registrations.py.
"""

from datetime import date
from datetime import datetime

from src.modules.fulfillment.domain.events.promise_events import LotPromiseChanged
from src.modules.fulfillment.domain.events.promise_events import ProjectPromiseChanged
from src.modules.platform.application.services.notification_rules import NotificationRule
from src.modules.platform.application.services.notification_rules import NotificationSender
from src.modules.platform.domain.entities.notification import make_notification
from src.modules.platform.domain.value_objects.notification_type import NotificationType
from src.modules.platform.domain.value_objects.permission import Permission
from src.shared_kernel.domain.events.base import DomainEvent

_COLOURS = {"green": "green", "yellow": "yellow", "red": "red"}


def _day(value: datetime | date | None) -> str:
    if value is None:
        return "none"
    return value.date().isoformat() if isinstance(value, datetime) else value.isoformat()


def _basis(estimated: bool, assumed: bool) -> str:
    if assumed:
        return " The forecast rests on an assumed material date."
    if estimated:
        return " The forecast rests on estimates."
    return ""


async def _on_lot_promise_changed(
    sender: NotificationSender, event: LotPromiseChanged, source_event_id: str
) -> None:
    colour = _COLOURS.get(event.status, event.status)
    message = (
        f"Lot {event.lot_number} of project {event.project_number} turned {colour} "
        f"(was {_COLOURS.get(event.previous_status, event.previous_status)}): forecast "
        f"finish {_day(event.forecast_finish)}, target {_day(event.target_date)}."
        f"{_basis(event.estimated, event.assumed)}"
    )
    for user in await sender.users_with_permission(Permission.WRITE_PRODUCTION_PLAN):
        await sender.notify(
            make_notification(
                user_id=user.id,
                type=NotificationType.PROMISE_CHANGED,
                title=f"Lot promise {colour}",
                message=message,
                project_id=event.project_id,
                source_event_id=source_event_id,
            )
        )


async def _on_project_promise_changed(
    sender: NotificationSender, event: ProjectPromiseChanged, source_event_id: str
) -> None:
    colour = _COLOURS.get(event.status, event.status)
    deciding = f", set by lot {event.deciding_lot_number}" if event.deciding_lot_number else ""
    message = (
        f"All made parts of project {event.project_number} turned {colour} "
        f"(was {_COLOURS.get(event.previous_status, event.previous_status)}): forecast "
        f"finish {_day(event.forecast_finish)}{deciding}, target {_day(event.target_date)}."
        f"{_basis(event.estimated, event.assumed)}"
    )
    for user in await sender.users_with_permission(Permission.WRITE_PRODUCTION_PLAN):
        await sender.notify(
            make_notification(
                user_id=user.id,
                type=NotificationType.PROMISE_CHANGED,
                title=f"Project promise {colour}",
                message=message,
                project_id=event.project_id,
                source_event_id=source_event_id,
            )
        )


PROMISE_NOTIFICATION_RULES: dict[type[DomainEvent], NotificationRule] = {
    LotPromiseChanged: _on_lot_promise_changed,
    ProjectPromiseChanged: _on_project_promise_changed,
}
