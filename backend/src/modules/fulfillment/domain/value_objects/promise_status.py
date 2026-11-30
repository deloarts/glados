"""The buffer status of a lot's or a project's promise and the reason that
set its forecast finish.

GREEN leaves at least the safety margin before the target date, YELLOW
finishes inside it and RED after the target date. UNKNOWN has no forecast
at all, because a step of the lot has no basis for one, and NO_TARGET has
no target date to measure the forecast against. Stored as plain string
columns.
"""

from enum import unique

from src.shared_kernel.domain.value_objects.value_enum import StrValueEnum


@unique
class PromiseStatus(StrValueEnum):
    """Buffer status of a lot or a project promise."""

    GREEN = "green"
    YELLOW = "yellow"
    RED = "red"
    UNKNOWN = "unknown"
    NO_TARGET = "no_target"


# The colours a planner is notified about. A change into or out of UNKNOWN
# or NO_TARGET still counts after the hysteresis, but raises no signal.
SIGNAL_PROMISE_STATUSES = frozenset({PromiseStatus.GREEN, PromiseStatus.YELLOW, PromiseStatus.RED})


@unique
class PromiseReason(StrValueEnum):
    """What set a forecast finish. The first group comes from the
    scheduler's own placement reason, the rest from the promise's estimates
    and from what keeps a lot from having a forecast."""

    READY_NOW = "ready_now"
    QUEUE = "queue"
    PREDECESSOR = "predecessor"
    ORDER_LINE = "order_line"
    RAW_MATERIAL = "raw_material"
    NOT_BEFORE = "not_before"
    IN_PROGRESS = "in_progress"
    PINNED = "pinned"
    FROZEN = "frozen"
    # Every piece of the deciding position is done.
    COMPLETED = "completed"
    # An open order the scheduler left undated, estimated from its minutes.
    ESTIMATED = "estimated"
    # A position, or part of its quantity, that has no order yet.
    ESTIMATED_WITHOUT_ORDER = "estimated_without_order"
    # A paused order, estimated from the minutes it has left.
    PAUSED_ESTIMATE = "paused_estimate"
    # An external step: the supplier's date, or its lead days.
    EXTERNAL_FORECAST = "external_forecast"
    # The raw material has no date, so the default lead time is assumed.
    MATERIAL_DATE_ASSUMED = "material_date_assumed"
    # The lot is on hold; the dates do not know about the hold.
    ON_HOLD = "on_hold"
    # The lot's orders wait on each other in a cycle.
    CHAIN_CYCLE = "chain_cycle"
    # An in-house step without any time estimate.
    NO_TIME_ESTIMATE = "no_time_estimate"
    # Neither the machine's calendar nor the default calendar has working time.
    NO_WORKING_TIME = "no_working_time"
    # The lot has no open position left to forecast.
    NO_POSITIONS = "no_positions"


@unique
class MaterialReadinessKind(StrValueEnum):
    """How the raw material of a lot's first step counts in the promise.
    READY is there or not needed, DATED has a delivery day, and ASSUMED
    arrives after the default material lead time, since nothing gives it a
    day."""

    READY = "ready"
    DATED = "dated"
    ASSUMED = "assumed"
