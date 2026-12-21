"""
The planned window of a production order as a user's edit sets it. Moving an
order to another place in a queue or to another queue drops its window, so
the order shows no stale dates until the next walk places it again; a pinned
order keeps its window, so it is never dropped here. A window a planner sets
by hand is laid on the calendar of the order's machine, or on the default
calendar for manual work, the one the walk dates manual work on.
"""

from datetime import date

from src.modules.fulfillment.application.services.scheduling_context import holiday_dates
from src.modules.fulfillment.domain.entities.production_order import ProductionOrder
from src.modules.fulfillment.domain.services.scheduling import MachineCalendar
from src.modules.fulfillment.domain.services.scheduling import build_machine_calendar
from src.modules.fulfillment.domain.value_objects.work_interval import DayHours
from src.modules.fulfillment.ports.outbound.fulfillment_settings_repository import (
    IFulfillmentSettingsRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.machine_calendar_repository import (
    IMachineCalendarRepository,
)
from src.modules.platform.application.services.tenant_timezone import tenant_zone


def drop_planned_window(order: ProductionOrder) -> None:
    """Clears the planned window of an order that is not pinned, for the
    next walk to place it again."""
    if order.pinned:
        return
    order.planned_start = None
    order.planned_end = None


async def window_calendar(
    machine_id: int | None,
    settings_repo: IFulfillmentSettingsRepository,
    calendar_repo: IMachineCalendarRepository,
) -> MachineCalendar:
    """The calendar a hand-set window of an order on `machine_id` is laid
    on, the default calendar for an order without a machine."""
    settings = await settings_repo.get_production()
    weekly_hours = None
    exceptions: dict[date, DayHours] = {}
    if machine_id is not None:
        working_hours = await calendar_repo.get_working_hours_by_machine_id(machine_id)
        weekly_hours = working_hours.weekly_hours if working_hours else None
        exceptions = {
            e.exception_date: e.hours
            for e in await calendar_repo.get_exceptions_by_machine_id(machine_id)
        }
    return build_machine_calendar(
        settings.default_weekly_hours,
        weekly_hours,
        exceptions,
        zone=await tenant_zone(settings_repo),
        holidays=await holiday_dates(calendar_repo),
    )
