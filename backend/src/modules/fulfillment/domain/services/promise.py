"""The promise of a lot: when its last position's pieces are ready, measured
against its target date as a buffer status.

The forecast finish is one forward pass over the lot's positions in their
order. A position ends at the latest of the actual ends of its completed
orders and the ends of its open orders, plus the wait after it, and never
before its predecessor's pieces are ready. An open order ends where the
scheduler dated it. Where the scheduler left it undated, the pass estimates
the end from the order's minutes on its machine's calendar, or on the admin
default calendar for a manual step, starting at the latest of the
predecessor's ready moment, the raw material for a first step, and now. A
position, or part of its quantity, without an order is estimated the same
way from its steps' minutes. An external step is ready on its supplier's
date, or after its lead days.

The estimate ignores machine queues, so it is optimistic. It is a
deliberately crude single pass with no scheduling rules of its own; it only
fills the gaps the scheduler leaves. The status UNKNOWN is kept for what has
no basis at all: orders that wait on each other in a cycle, an in-house step
without any time estimate, and an order for which no calendar has working
time.
"""

from collections.abc import Callable
from collections.abc import Iterable
from collections.abc import Mapping
from collections.abc import Sequence
from dataclasses import dataclass
from dataclasses import replace
from datetime import date
from datetime import datetime
from datetime import timedelta
from datetime import tzinfo

from src.modules.fulfillment.domain.entities.lot_position import LotPosition
from src.modules.fulfillment.domain.entities.production_lot import ProductionLot
from src.modules.fulfillment.domain.entities.production_order import ProductionOrder
from src.modules.fulfillment.domain.errors import NoWorkingTimeError
from src.modules.fulfillment.domain.policies.booked_work import BookedOrder
from src.modules.fulfillment.domain.policies.booked_work import clip_to_windows
from src.modules.fulfillment.domain.policies.booked_work import derive_work_spans
from src.modules.fulfillment.domain.policies.wait_after import position_wait_after_minutes
from src.modules.fulfillment.domain.policies.wait_after import ready_after_wait
from src.modules.fulfillment.domain.policies.wait_after import step_waits
from src.modules.fulfillment.domain.services.production_order_rules import (
    resolve_effective_per_piece_minutes,
)
from src.modules.fulfillment.domain.services.scheduling._shared import day_of
from src.modules.fulfillment.domain.services.scheduling._shared import day_start
from src.modules.fulfillment.domain.services.scheduling.external_work import (
    is_outsourced_unassigned,
)
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import MachineCalendar
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import place
from src.modules.fulfillment.domain.services.scheduling.walk_context import PredecessorPosition
from src.modules.fulfillment.domain.services.scheduling.walk_context import (
    resolve_external_forecast,
)
from src.modules.fulfillment.domain.value_objects.lot_status import LotPositionKind
from src.modules.fulfillment.domain.value_objects.lot_status import LotPositionStatus
from src.modules.fulfillment.domain.value_objects.lot_status import LotStatus
from src.modules.fulfillment.domain.value_objects.production_status import ProductionOrderStatus
from src.modules.fulfillment.domain.value_objects.promise_status import MaterialReadinessKind
from src.modules.fulfillment.domain.value_objects.promise_status import PromiseReason
from src.modules.fulfillment.domain.value_objects.promise_status import PromiseStatus
from src.modules.platform.domain.services.quantities import quantity_gt
from src.shared_kernel.domain.services.clock import as_utc

# How far back the margin of a GREEN status may search for working days,
# so a calendar without any working time cannot loop forever.
_MARGIN_SEARCH_DAYS = 400

_IN_HOUSE_KINDS = frozenset({LotPositionKind.INTERNAL, LotPositionKind.MIXED})
_EXTERNAL_KINDS = frozenset({LotPositionKind.EXTERNAL, LotPositionKind.MIXED})


@dataclass(frozen=True)
class MaterialReadiness:
    """When the raw material of a lot's first step is there. `day` is the
    delivery day for DATED and the assumed one for ASSUMED, and None for
    READY."""

    kind: MaterialReadinessKind
    day: date | None = None


MATERIAL_READY = MaterialReadiness(MaterialReadinessKind.READY)


@dataclass(frozen=True)
class ScheduledEnd:
    """What the scheduler gave an open order: its planned end, None when it
    left the order undated, and the reason for its start."""

    planned_end: datetime | None
    reason: PromiseReason


@dataclass(frozen=True)
class LotForecastInput:
    """One lot as the forecast reads it. `chain` describes its open
    positions as the scheduler's chain description does, by position id,
    and `cycle_order_ids` holds the orders the scheduler found waiting on
    each other."""

    lot: ProductionLot
    orders_by_position: Mapping[int, Sequence[ProductionOrder]]
    chain: Mapping[int, PredecessorPosition]
    material: MaterialReadiness
    cycle_order_ids: frozenset[int] = frozenset()


@dataclass(frozen=True)
class ForecastEnvironment:
    now: datetime
    zone: tzinfo
    response_time_days: int
    default_calendar: MachineCalendar
    machine_calendars: Mapping[int, MachineCalendar]
    scheduled: Mapping[int, ScheduledEnd]


@dataclass(frozen=True)
class LotForecast:
    """The forecast finish of a lot, None when it is unknown, with the
    reason and the position that set it."""

    finish: datetime | None
    reason: PromiseReason
    deciding_position_id: int | None
    estimated: bool
    assumed: bool

    @property
    def unknown(self) -> bool:
        return self.finish is None


@dataclass(frozen=True)
class _Mark:
    """A moment some pieces are ready, with what set it."""

    moment: datetime
    reason: PromiseReason
    position_id: int
    estimated: bool = False
    assumed: bool = False


class _Unknown(Exception):
    def __init__(self, reason: PromiseReason, position_id: int | None) -> None:
        super().__init__(reason.value)
        self.reason = reason
        self.position_id = position_id


def forecast_lot(data: LotForecastInput, env: ForecastEnvironment) -> LotForecast:
    """The forecast finish of the lot, as the module docstring describes."""
    lot = data.lot
    positions = sorted(
        (p for p in lot.positions if p.status != LotPositionStatus.CANCELED),
        key=lambda p: p.sequence,
    )
    cycle = _cycle_position(positions, data)
    if cycle is not None:
        return LotForecast(None, PromiseReason.CHAIN_CYCLE, cycle, False, False)
    if not positions:
        return LotForecast(None, PromiseReason.NO_POSITIONS, None, False, False)
    ready: _Mark | None = None
    estimated = False
    assumed = False
    try:
        for position in positions:
            ready = _position_ready(position, ready, data, env)
            estimated = estimated or ready.estimated
            assumed = assumed or ready.assumed
    except _Unknown as unknown:
        return LotForecast(None, unknown.reason, unknown.position_id, estimated, assumed)
    assert ready is not None
    reason = PromiseReason.ON_HOLD if lot.status == LotStatus.ON_HOLD else ready.reason
    return LotForecast(ready.moment, reason, ready.position_id, estimated, assumed)


def _cycle_position(positions: Sequence[LotPosition], data: LotForecastInput) -> int | None:
    if not data.cycle_order_ids:
        return None
    for position in positions:
        for order in data.orders_by_position.get(position.id, ()):
            if order.id in data.cycle_order_ids:
                return position.id
    return None


def _position_ready(
    position: LotPosition, previous: _Mark | None, data: LotForecastInput, env: ForecastEnvironment
) -> _Mark:
    """When the position's pieces are ready, never before `previous`."""
    wait = position_wait_after_minutes(position.kind, step_waits(position.steps))
    orders = [
        o
        for o in data.orders_by_position.get(position.id, ())
        if o.status != ProductionOrderStatus.CANCELED
    ]
    marks: list[_Mark] = []
    if position.status == LotPositionStatus.COMPLETED:
        marks.append(_completed_mark(position, orders, wait, previous, env))
    else:
        marks.extend(_in_house_marks(position, orders, wait, previous, data, env))
        external = _external_mark(position, previous, data, env)
        if external is not None:
            marks.append(external)
    if not marks:
        # Nothing to do here, such as an empty position; it passes the
        # pieces on as they come.
        marks.append(previous or _Mark(env.now, PromiseReason.READY_NOW, position.id))
    end = max(marks, key=lambda m: m.moment)
    if previous is not None and previous.moment > end.moment:
        return replace(previous, estimated=end.estimated, assumed=end.assumed)
    return end


def _completed_mark(
    position: LotPosition,
    orders: Sequence[ProductionOrder],
    wait: int,
    previous: _Mark | None,
    env: ForecastEnvironment,
) -> _Mark:
    ends = [o.actual_end for o in orders if o.actual_end is not None]
    if ends:
        return _Mark(ready_after_wait(max(ends), wait), PromiseReason.COMPLETED, position.id)
    delivered = position.order_item_delivery_date
    if delivered is not None:
        return _Mark(as_utc(delivered), PromiseReason.COMPLETED, position.id)
    return _Mark(previous.moment if previous else env.now, PromiseReason.COMPLETED, position.id)


def _in_house_marks(
    position: LotPosition,
    orders: Sequence[ProductionOrder],
    wait: int,
    previous: _Mark | None,
    data: LotForecastInput,
    env: ForecastEnvironment,
) -> list[_Mark]:
    marks: list[_Mark] = []
    for order in orders:
        if order.status == ProductionOrderStatus.COMPLETED:
            if order.actual_end is not None:
                marks.append(
                    _Mark(
                        ready_after_wait(order.actual_end, wait),
                        PromiseReason.COMPLETED,
                        position.id,
                    )
                )
            continue
        marks.append(_open_order_mark(position, order, wait, previous, data, env))
    if _done_in_house(position):
        missing = position.quantity - sum(o.quantity for o in orders)
        if quantity_gt(missing, 0.0):
            marks.append(_without_order_mark(position, missing, wait, previous, data, env))
    return marks


def _done_in_house(position: LotPosition) -> bool:
    """Whether the position's pieces are made in house: an INTERNAL one, and
    an UNASSIGNED one that no supplier usually does."""
    return position.kind == LotPositionKind.INTERNAL or (
        position.kind == LotPositionKind.UNASSIGNED and not is_outsourced_unassigned(position)
    )


def _open_order_mark(
    position: LotPosition,
    order: ProductionOrder,
    wait: int,
    previous: _Mark | None,
    data: LotForecastInput,
    env: ForecastEnvironment,
) -> _Mark:
    scheduled = env.scheduled.get(order.id)
    if scheduled is not None and scheduled.planned_end is not None:
        return _Mark(ready_after_wait(scheduled.planned_end, wait), scheduled.reason, position.id)
    if order.status == ProductionOrderStatus.PAUSED:
        minutes = paused_remaining_minutes(order, position, _calendar_for(order, env), env.now)
        reason = PromiseReason.PAUSED_ESTIMATE
    else:
        if not _has_time_estimate(position) and order.estimated_duration_minutes <= 0:
            raise _Unknown(PromiseReason.NO_TIME_ESTIMATE, position.id)
        minutes = order.estimated_duration_minutes
        reason = PromiseReason.ESTIMATED
    return _estimate(position, minutes, reason, wait, previous, data, env, order)


def _without_order_mark(
    position: LotPosition,
    pieces: float,
    wait: int,
    previous: _Mark | None,
    data: LotForecastInput,
    env: ForecastEnvironment,
) -> _Mark:
    if not _has_time_estimate(position):
        raise _Unknown(PromiseReason.NO_TIME_ESTIMATE, position.id)
    minutes = step_minutes(position, pieces)
    return _estimate(
        position, minutes, PromiseReason.ESTIMATED_WITHOUT_ORDER, wait, previous, data, env, None
    )


def _estimate(
    position: LotPosition,
    minutes: int,
    reason: PromiseReason,
    wait: int,
    previous: _Mark | None,
    data: LotForecastInput,
    env: ForecastEnvironment,
    order: ProductionOrder | None,
) -> _Mark:
    """Places `minutes` from the latest of the predecessor, the raw
    material of a first step and now."""
    start = env.now
    assumed = False
    if previous is not None and previous.moment > start:
        start = previous.moment
    if position.sequence == 1 and data.material.day is not None:
        material_at = day_start(
            data.material.day + timedelta(days=env.response_time_days), env.zone
        )
        if material_at > start:
            start = material_at
            if data.material.kind == MaterialReadinessKind.ASSUMED:
                reason = PromiseReason.MATERIAL_DATE_ASSUMED
                assumed = True
            else:
                reason = PromiseReason.RAW_MATERIAL
    calendars = [env.default_calendar]
    if order is not None and order.machine_id is not None:
        machine_calendar = env.machine_calendars.get(order.machine_id)
        if machine_calendar is not None:
            calendars.insert(0, machine_calendar)
    for calendar in calendars:
        try:
            _start, end = place(start, max(minutes, 0), calendar)
        except NoWorkingTimeError:
            continue
        return _Mark(ready_after_wait(end, wait), reason, position.id, True, assumed)
    raise _Unknown(PromiseReason.NO_WORKING_TIME, position.id)


def _external_mark(
    position: LotPosition, previous: _Mark | None, data: LotForecastInput, env: ForecastEnvironment
) -> _Mark | None:
    """When the external share of the position is back, on the day of its
    supplier date or after its lead days, plus the response time."""
    if position.kind not in _EXTERNAL_KINDS and not is_outsourced_unassigned(position):
        return None
    described = data.chain.get(position.id)
    if described is None:
        return None
    if described.external_ready_at is not None:
        day = described.external_ready_at
        reason = PromiseReason.ORDER_LINE
        estimated = False
    else:
        base = day_of(previous.moment, env.zone) if previous is not None else None
        material_day = data.material.day if data.material.day is not None else env_today(env)
        forecast = resolve_external_forecast(
            replace(described, material_ready_at=material_day), base or env_today(env), 0
        )
        if forecast.planned_delivery_date is None:
            raise _Unknown(PromiseReason.NO_TIME_ESTIMATE, position.id)
        day = forecast.planned_delivery_date
        reason = PromiseReason.EXTERNAL_FORECAST
        estimated = True
    moment = day_start(day + timedelta(days=env.response_time_days), env.zone)
    return _Mark(moment, reason, position.id, estimated)


def env_today(env: ForecastEnvironment) -> date:
    return day_of(env.now, env.zone)


def _has_time_estimate(position: LotPosition) -> bool:
    """Whether any step of the position carries a time estimate at all."""
    return any(
        step.estimated_setup_minutes is not None
        or step.estimated_minutes_per_piece is not None
        or step.time_budget_per_piece is not None
        for step in position.steps
    )


def step_minutes(position: LotPosition, pieces: float) -> int:
    """The steps' setup plus their minutes per piece for `pieces`."""
    minutes = 0.0
    for step in position.steps:
        per_piece, _source = resolve_effective_per_piece_minutes(step)
        minutes += (step.estimated_setup_minutes or 0) + per_piece * pieces
    return round(minutes)


def _calendar_for(order: ProductionOrder, env: ForecastEnvironment) -> MachineCalendar:
    if order.machine_id is not None and order.machine_id in env.machine_calendars:
        return env.machine_calendars[order.machine_id]
    return env.default_calendar


def paused_remaining_minutes(
    order: ProductionOrder, position: LotPosition, calendar: MachineCalendar, now: datetime
) -> int:
    """The minutes a paused order has left. With booked pieces, the pieces
    left times the minutes per piece, without setup, since the machine is
    set up already. Without any, the estimate less the working minutes
    already spent in its closed work spans, at least 0, so the forecast does
    not jump at a pause."""
    per_piece = sum(resolve_effective_per_piece_minutes(step)[0] for step in position.steps)
    processed = order.pieces_processed
    if processed > 0 and per_piece > 0:
        return round(max(order.quantity - processed, 0.0) * per_piece)
    spans = derive_work_spans(
        BookedOrder(
            actual_start=order.actual_start,
            actual_end=order.actual_end,
            canceled_at=order.canceled_at,
            quantity=order.quantity,
            first_started_operator_id=order.first_started_operator_id,
            interruptions=order.interruptions,
            completions=order.completions,
        ),
        now,
    )
    if not spans:
        return order.estimated_duration_minutes
    windows = _windows_between(calendar, spans[0].start, as_utc(now))
    spent = sum(span.minutes for span in clip_to_windows(spans, windows).inside)
    return max(round(order.estimated_duration_minutes - spent), 0)


def _windows_between(
    calendar: MachineCalendar, start: datetime, end: datetime
) -> list[tuple[datetime, datetime]]:
    first = day_of(start, calendar.zone) - timedelta(days=1)
    last = day_of(end, calendar.zone)
    windows: list[tuple[datetime, datetime]] = []
    for offset in range((last - first).days + 1):
        windows.extend(calendar.windows_on(first + timedelta(days=offset)))
    return sorted(windows)


def latest_green_day(target: date, margin_working_days: int, calendar: MachineCalendar) -> date:
    """The last day a finish still leaves `margin_working_days` working days
    of the calendar before the target date."""
    day = target
    left = max(margin_working_days, 0)
    for _ in range(_MARGIN_SEARCH_DAYS):
        if left == 0:
            return day
        day -= timedelta(days=1)
        if calendar.minutes_available_on(day) > 0:
            left -= 1
    return day


def promise_status(
    finish: datetime | None,
    target: date | None,
    margin_working_days: int,
    calendar: MachineCalendar,
    zone: tzinfo,
) -> PromiseStatus:
    """The buffer status of a forecast finish against a target date. An
    unknown finish is UNKNOWN even without a target, since it points to
    something a planner can fix."""
    if finish is None:
        return PromiseStatus.UNKNOWN
    if target is None:
        return PromiseStatus.NO_TARGET
    finish_day = day_of(finish, zone)
    if finish_day > target:
        return PromiseStatus.RED
    if finish_day > latest_green_day(target, margin_working_days, calendar):
        return PromiseStatus.YELLOW
    return PromiseStatus.GREEN


@dataclass(frozen=True)
class HeldStatus:
    """The colour that counts, since when, and the colour waiting for the
    hysteresis time to pass."""

    status: PromiseStatus
    since: datetime
    pending: PromiseStatus | None = None
    pending_since: datetime | None = None


def apply_hysteresis(
    previous: HeldStatus | None, computed: PromiseStatus, now: datetime, hold: timedelta
) -> tuple[HeldStatus, PromiseStatus | None]:
    """The held status after a new computation, and the colour it changed
    from when the change counts now. A first status counts at once without
    a change, and a new colour counts once it has been computed for `hold`."""
    if previous is None:
        return HeldStatus(computed, now), None
    if computed == previous.status:
        return HeldStatus(previous.status, previous.since), None
    if previous.pending == computed and previous.pending_since is not None:
        if as_utc(now) - as_utc(previous.pending_since) >= hold:
            return HeldStatus(computed, now), previous.status
        return previous, None
    if hold <= timedelta(0):
        return HeldStatus(computed, now), previous.status
    return HeldStatus(previous.status, previous.since, computed, now), None


@dataclass(frozen=True)
class LotPromiseSnapshot:
    """What a project's promise reads of one of its open lots."""

    lot_id: int
    forecast: LotForecast
    held: PromiseStatus


@dataclass(frozen=True)
class ProjectForecast:
    finish: datetime | None
    reason: PromiseReason
    deciding_lot_id: int | None
    estimated: bool
    assumed: bool
    lot_count: int
    green_lot_count: int


def forecast_project(lots: Iterable[LotPromiseSnapshot]) -> ProjectForecast:
    """The "all made parts ready" forecast of a project: the latest
    forecast finish over its open lots, unknown when any of them is."""
    snapshots = sorted(lots, key=lambda s: s.lot_id)
    green = sum(1 for s in snapshots if s.held == PromiseStatus.GREEN)
    estimated = any(s.forecast.estimated for s in snapshots)
    assumed = any(s.forecast.assumed for s in snapshots)
    unknown = next((s for s in snapshots if s.forecast.unknown), None)
    if unknown is not None:
        return ProjectForecast(
            None, unknown.forecast.reason, unknown.lot_id, estimated, assumed, len(snapshots), green
        )
    if not snapshots:
        return ProjectForecast(None, PromiseReason.NO_POSITIONS, None, False, False, 0, 0)
    latest = _latest(snapshots, lambda s: s.forecast.finish)
    return ProjectForecast(
        latest.forecast.finish,
        latest.forecast.reason,
        latest.lot_id,
        estimated,
        assumed,
        len(snapshots),
        green,
    )


def _latest(
    snapshots: Sequence[LotPromiseSnapshot],
    finish: Callable[[LotPromiseSnapshot], datetime | None],
) -> LotPromiseSnapshot:
    best = snapshots[0]
    for snapshot in snapshots[1:]:
        current = finish(snapshot)
        top = finish(best)
        if current is not None and (top is None or current > top):
            best = snapshot
    return best
