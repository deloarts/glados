"""
The rules of the lot promise (domain/services/promise.py): the forecast
finish over a lot's positions from the scheduler's dates and the promise's
own estimates, the buffer status against the target date, the hysteresis,
and the project's "all made parts ready" forecast.
"""

from dataclasses import replace
from datetime import UTC
from datetime import date
from datetime import datetime
from datetime import timedelta
from zoneinfo import ZoneInfo

from src.modules.fulfillment.domain.entities.lot_position import LotPosition
from src.modules.fulfillment.domain.entities.lot_step import LotStep
from src.modules.fulfillment.domain.entities.production_lot import ProductionLot
from src.modules.fulfillment.domain.entities.production_order import ProductionOrder
from src.modules.fulfillment.domain.entities.production_order_completion import (
    ProductionOrderCompletion,
)
from src.modules.fulfillment.domain.services.promise import MATERIAL_READY
from src.modules.fulfillment.domain.services.promise import ForecastEnvironment
from src.modules.fulfillment.domain.services.promise import HeldStatus
from src.modules.fulfillment.domain.services.promise import LotForecast
from src.modules.fulfillment.domain.services.promise import LotForecastInput
from src.modules.fulfillment.domain.services.promise import LotPromiseSnapshot
from src.modules.fulfillment.domain.services.promise import MaterialReadiness
from src.modules.fulfillment.domain.services.promise import ScheduledEnd
from src.modules.fulfillment.domain.services.promise import apply_hysteresis
from src.modules.fulfillment.domain.services.promise import forecast_lot
from src.modules.fulfillment.domain.services.promise import forecast_project
from src.modules.fulfillment.domain.services.promise import latest_green_day
from src.modules.fulfillment.domain.services.promise import paused_remaining_minutes
from src.modules.fulfillment.domain.services.promise import promise_status
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import (
    build_machine_calendar,
)
from src.modules.fulfillment.domain.services.scheduling.walk_context import PredecessorPosition
from src.modules.fulfillment.domain.value_objects.lot_status import LotPositionKind
from src.modules.fulfillment.domain.value_objects.lot_status import LotPositionStatus
from src.modules.fulfillment.domain.value_objects.lot_status import LotStatus
from src.modules.fulfillment.domain.value_objects.production_status import ProductionOrderStatus
from src.modules.fulfillment.domain.value_objects.production_status import UrgencyClass
from src.modules.fulfillment.domain.value_objects.promise_status import MaterialReadinessKind
from src.modules.fulfillment.domain.value_objects.promise_status import PromiseReason
from src.modules.fulfillment.domain.value_objects.promise_status import PromiseStatus
from src.modules.platform.domain.value_objects.localized_text import LocalizedText

VIENNA = ZoneInfo("Europe/Vienna")
# Monday to Friday, eight hours from 08:00.
WEEKDAYS = {0: 480, 1: 480, 2: 480, 3: 480, 4: 480, 5: 0, 6: 0}
CALENDAR = build_machine_calendar(WEEKDAYS, None, {}, zone=VIENNA)
# Monday 2 March 2026, 09:00 in Vienna.
NOW = datetime(2026, 3, 2, 8, 0, tzinfo=UTC)


def _step(position_id: int, setup: int | None = 10, per_piece: float | None = 2.0) -> LotStep:
    return LotStep(
        id=position_id * 10,
        created=date(2026, 1, 1),
        note=None,
        estimated_setup_minutes=setup,
        estimated_minutes_per_piece=per_piece,
        sequence=position_id,
        creator_id=1,
        fabrication_method_id=1,
        lot_id=1,
        position_id=position_id,
        source_process_id=None,
        fabrication_method_name=LocalizedText({"enGB": "Milling"}),
    )


def _position(
    id: int,
    kind: LotPositionKind = LotPositionKind.INTERNAL,
    status: LotPositionStatus = LotPositionStatus.ORDERED_OR_QUEUED,
    steps: list[LotStep] | None = None,
) -> LotPosition:
    return LotPosition(
        id=id,
        created=date(2026, 1, 1),
        changed=None,
        changes=[],
        sequence=id,
        kind=kind,
        status=status,
        quantity=10.0,
        quantity_completed=0.0,
        note=None,
        creator_id=1,
        lot_id=1,
        steps=steps if steps is not None else [_step(id)],
    )


def _order(
    id: int,
    position_id: int,
    status: ProductionOrderStatus = ProductionOrderStatus.QUEUED,
    minutes: int = 30,
) -> ProductionOrder:
    return ProductionOrder(
        id=id,
        created=date(2026, 1, 1),
        changed=None,
        changes=[],
        production_order_number=f"PO-{id}",
        status=status,
        priority=UrgencyClass.NORMAL,
        pinned=False,
        queue_sequence=1,
        quantity=10.0,
        quantity_completed=0.0,
        estimated_duration_minutes=minutes,
        note=None,
        planned_start=None,
        planned_end=None,
        not_before=None,
        actual_start=None,
        actual_end=None,
        creator_id=1,
        machine_id=None,
        lot_position_id=position_id,
    )


def _lot(positions: list[LotPosition], status: LotStatus = LotStatus.PLANNED) -> ProductionLot:
    return ProductionLot(
        id=1,
        created=date(2026, 1, 1),
        changed=None,
        changes=[],
        lot_number="LOT-0001",
        quantity=10.0,
        status=status,
        priority=UrgencyClass.NORMAL,
        note=None,
        creator_id=1,
        made_item_id=1,
        project_id=1,
        input_demand_id=None,
        positions=positions,
    )


def _env(scheduled: dict[int, ScheduledEnd] | None = None) -> ForecastEnvironment:
    return ForecastEnvironment(
        now=NOW,
        zone=VIENNA,
        response_time_days=0,
        default_calendar=CALENDAR,
        machine_calendars={},
        scheduled=scheduled or {},
    )


def _input(
    lot: ProductionLot,
    orders: list[ProductionOrder],
    material: MaterialReadiness = MATERIAL_READY,
    cycle: frozenset[int] = frozenset(),
) -> LotForecastInput:
    by_position: dict[int, list[ProductionOrder]] = {}
    for order in orders:
        by_position.setdefault(order.lot_position_id, []).append(order)
    return LotForecastInput(
        lot=lot,
        orders_by_position=by_position,
        chain={},
        material=material,
        cycle_order_ids=cycle,
    )


def test_a_scheduled_order_sets_the_finish_with_the_schedulers_reason() -> None:
    end = NOW + timedelta(hours=3)
    lot = _lot([_position(1)])
    forecast = forecast_lot(
        _input(lot, [_order(11, 1)]), _env({11: ScheduledEnd(end, PromiseReason.QUEUE)})
    )
    assert forecast == LotForecast(end, PromiseReason.QUEUE, 1, False, False)


def test_an_undated_successor_is_estimated_from_its_predecessors_end() -> None:
    end = NOW + timedelta(hours=1)
    lot = _lot([_position(1), _position(2)])
    forecast = forecast_lot(
        _input(lot, [_order(11, 1), _order(12, 2, minutes=60)]),
        _env({11: ScheduledEnd(end, PromiseReason.READY_NOW)}),
    )
    assert forecast.finish == end + timedelta(minutes=60)
    assert forecast.reason == PromiseReason.ESTIMATED
    assert forecast.deciding_position_id == 2
    assert forecast.estimated


def test_a_position_without_an_order_is_estimated_from_its_steps() -> None:
    # Ten pieces at two minutes plus ten minutes of setup.
    forecast = forecast_lot(_input(_lot([_position(1)]), []), _env())
    assert forecast.finish == NOW + timedelta(minutes=30)
    assert forecast.reason == PromiseReason.ESTIMATED_WITHOUT_ORDER


def test_a_step_without_any_time_estimate_leaves_the_lot_unknown() -> None:
    position = _position(1, steps=[_step(1, setup=None, per_piece=None)])
    forecast = forecast_lot(_input(_lot([position]), []), _env())
    assert forecast.unknown
    assert forecast.reason == PromiseReason.NO_TIME_ESTIMATE
    assert forecast.deciding_position_id == 1


def test_orders_in_a_cycle_leave_the_lot_unknown() -> None:
    lot = _lot([_position(1)])
    forecast = forecast_lot(_input(lot, [_order(11, 1)], cycle=frozenset({11})), _env())
    assert forecast.unknown
    assert forecast.reason == PromiseReason.CHAIN_CYCLE


def test_an_assumed_material_date_delays_the_first_step_and_says_so() -> None:
    material = MaterialReadiness(MaterialReadinessKind.ASSUMED, date(2026, 3, 9))
    forecast = forecast_lot(_input(_lot([_position(1)]), [], material), _env())
    assert forecast.finish is not None
    assert forecast.finish.astimezone(VIENNA).date() == date(2026, 3, 9)
    assert forecast.reason == PromiseReason.MATERIAL_DATE_ASSUMED
    assert forecast.assumed


def test_a_held_lot_carries_the_on_hold_reason_whatever_its_dates() -> None:
    end = NOW + timedelta(hours=3)
    lot = _lot([_position(1)], status=LotStatus.ON_HOLD)
    forecast = forecast_lot(
        _input(lot, [_order(11, 1)]), _env({11: ScheduledEnd(end, PromiseReason.QUEUE)})
    )
    assert forecast.finish == end
    assert forecast.reason == PromiseReason.ON_HOLD


def test_a_paused_order_with_booked_pieces_has_the_pieces_left_to_do() -> None:
    order = replace(
        _order(11, 1, ProductionOrderStatus.PAUSED),
        actual_start=NOW - timedelta(hours=2),
        completions=[
            ProductionOrderCompletion(
                id=1,
                production_order_id=11,
                quantity=4.0,
                quantity_accepted=4.0,
                quantity_rejected=0.0,
                completion_date=date(2026, 3, 2),
                note=None,
                operator_id=1,
                recorded_by_id=1,
                created=NOW - timedelta(hours=1),
            )
        ],
    )
    # Six pieces left at two minutes each, without the setup.
    assert paused_remaining_minutes(order, _position(1), CALENDAR, NOW) == 12
    forecast = forecast_lot(_input(_lot([_position(1)]), [order]), _env())
    assert forecast.reason == PromiseReason.PAUSED_ESTIMATE
    assert forecast.finish == NOW + timedelta(minutes=12)


def test_a_completed_position_counts_from_its_actual_end() -> None:
    done = replace(
        _order(11, 1, ProductionOrderStatus.COMPLETED), actual_end=NOW - timedelta(days=1)
    )
    position = _position(1, status=LotPositionStatus.COMPLETED)
    forecast = forecast_lot(_input(_lot([position]), [done]), _env())
    assert forecast.finish == NOW - timedelta(days=1)
    assert forecast.reason == PromiseReason.COMPLETED


def _unordered_external(sequence: int) -> dict[int, PredecessorPosition]:
    """The chain of a supplier step nobody has ordered yet, as the walk describes it today."""
    return {
        sequence: PredecessorPosition(
            position_id=sequence,
            sequence=sequence,
            kind=LotPositionKind.EXTERNAL.value,
            external_ready_at=None,
            stored_internal_ready_at=None,
            lead_days=5,
            forecast_floor=NOW.date(),
        )
    }


def _forecast_day(data: LotForecastInput) -> date:
    forecast = forecast_lot(data, replace(_env(), response_time_days=2))
    assert forecast.reason == PromiseReason.EXTERNAL_FORECAST
    assert forecast.finish is not None
    return forecast.finish.astimezone(VIENNA).date()


def test_an_unordered_external_step_after_finished_work_counts_from_today() -> None:
    done = replace(
        _order(11, 1, ProductionOrderStatus.COMPLETED), actual_end=NOW - timedelta(days=30)
    )
    lot = _lot(
        [
            _position(1, status=LotPositionStatus.COMPLETED),
            _position(2, LotPositionKind.EXTERNAL),
        ]
    )
    data = replace(_input(lot, [done]), chain=_unordered_external(2))
    assert _forecast_day(data) == date(2026, 3, 9)


def test_an_unordered_first_step_counts_from_today_when_the_material_came_earlier() -> None:
    material = replace(MATERIAL_READY, day=date(2026, 1, 15))
    lot = _lot([_position(1, LotPositionKind.EXTERNAL)])
    data = replace(_input(lot, [], material), chain=_unordered_external(1))
    assert _forecast_day(data) == date(2026, 3, 9)


def test_the_margin_counts_working_days_back_over_a_weekend() -> None:
    # Two working days before Monday 9 March are Thursday and Friday.
    assert latest_green_day(date(2026, 3, 9), 2, CALENDAR) == date(2026, 3, 5)


def test_the_status_is_green_inside_the_margin_yellow_before_and_red_after_the_target() -> None:
    target = date(2026, 3, 9)

    def at(day: date) -> datetime:
        return datetime.combine(day, datetime.min.time(), tzinfo=VIENNA) + timedelta(hours=12)

    assert promise_status(at(date(2026, 3, 5)), target, 2, CALENDAR, VIENNA) == PromiseStatus.GREEN
    assert promise_status(at(date(2026, 3, 6)), target, 2, CALENDAR, VIENNA) == PromiseStatus.YELLOW
    assert promise_status(at(date(2026, 3, 10)), target, 2, CALENDAR, VIENNA) == PromiseStatus.RED
    assert promise_status(None, target, 2, CALENDAR, VIENNA) == PromiseStatus.UNKNOWN
    assert promise_status(NOW, None, 2, CALENDAR, VIENNA) == PromiseStatus.NO_TARGET


def test_a_first_status_counts_at_once_and_raises_no_change() -> None:
    held, changed = apply_hysteresis(None, PromiseStatus.RED, NOW, timedelta(hours=2))
    assert held == HeldStatus(PromiseStatus.RED, NOW)
    assert changed is None


def test_a_new_colour_counts_only_after_it_held_for_the_hysteresis_time() -> None:
    hold = timedelta(hours=2)
    green = HeldStatus(PromiseStatus.GREEN, NOW - timedelta(days=1))
    pending, changed = apply_hysteresis(green, PromiseStatus.RED, NOW, hold)
    assert changed is None
    assert pending.status == PromiseStatus.GREEN
    assert pending.pending == PromiseStatus.RED

    still, changed = apply_hysteresis(pending, PromiseStatus.RED, NOW + timedelta(hours=1), hold)
    assert changed is None
    assert still == pending

    later = NOW + timedelta(hours=2)
    held, changed = apply_hysteresis(still, PromiseStatus.RED, later, hold)
    assert held == HeldStatus(PromiseStatus.RED, later)
    assert changed == PromiseStatus.GREEN


def test_a_colour_that_flips_back_clears_the_pending_one() -> None:
    green = HeldStatus(
        PromiseStatus.GREEN, NOW - timedelta(days=1), PromiseStatus.RED, NOW - timedelta(hours=1)
    )
    held, changed = apply_hysteresis(green, PromiseStatus.GREEN, NOW, timedelta(hours=2))
    assert held == HeldStatus(PromiseStatus.GREEN, NOW - timedelta(days=1))
    assert changed is None


def _snapshot(lot_id: int, finish: datetime | None, held: PromiseStatus) -> LotPromiseSnapshot:
    reason = PromiseReason.QUEUE if finish else PromiseReason.CHAIN_CYCLE
    return LotPromiseSnapshot(lot_id, LotForecast(finish, reason, 1, False, False), held)


def test_a_project_finishes_with_its_latest_lot() -> None:
    forecast = forecast_project(
        [
            _snapshot(1, NOW + timedelta(days=1), PromiseStatus.GREEN),
            _snapshot(2, NOW + timedelta(days=3), PromiseStatus.YELLOW),
        ]
    )
    assert forecast.finish == NOW + timedelta(days=3)
    assert forecast.deciding_lot_id == 2
    assert (forecast.lot_count, forecast.green_lot_count) == (2, 1)


def test_a_project_with_an_unknown_lot_is_unknown() -> None:
    forecast = forecast_project(
        [
            _snapshot(1, NOW + timedelta(days=1), PromiseStatus.GREEN),
            _snapshot(2, None, PromiseStatus.UNKNOWN),
        ]
    )
    assert forecast.finish is None
    assert forecast.deciding_lot_id == 2
