"""The people part of one repair run: it turns each order's steps into
phases (people.py), places a queued order's phases against its machine and
its people, accounts the windows the run keeps before anything else draws,
and keeps the record of every order's phases and draws.

The repair asks it for each order it places. An order without steps in the
planning inputs, or one whose dates the run keeps, is placed by the walk's
rules as before; a kept window is accounted once, up front, so it draws
before every other phase, as the draw order asks.
"""

from collections.abc import Mapping
from collections.abc import Sequence
from dataclasses import dataclass
from dataclasses import replace
from datetime import datetime

from src.modules.fulfillment.domain.services.scheduling.engine.people import Ledger
from src.modules.fulfillment.domain.services.scheduling.engine.people import NoCrewHoursError
from src.modules.fulfillment.domain.services.scheduling.engine.people import OrderPeople
from src.modules.fulfillment.domain.services.scheduling.engine.people import PeopleRecord
from src.modules.fulfillment.domain.services.scheduling.engine.people import PeopleSource
from src.modules.fulfillment.domain.services.scheduling.engine.people import PhaseSpec
from src.modules.fulfillment.domain.services.scheduling.engine.people import account_window
from src.modules.fulfillment.domain.services.scheduling.engine.people import phase_specs
from src.modules.fulfillment.domain.services.scheduling.engine.people import place_phases
from src.modules.fulfillment.domain.services.scheduling.engine.people import with_unattended_hours
from src.modules.fulfillment.domain.services.scheduling.engine.planning import EnginePlanning
from src.modules.fulfillment.domain.services.scheduling.engine.planning import MachinePlanningRow
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import MachineCalendar
from src.modules.fulfillment.domain.services.scheduling.walk_context import OrderSchedulingContext
from src.modules.fulfillment.domain.services.scheduling.walk_rules import KeptWindow
from src.modules.fulfillment.domain.services.scheduling.walk_rules import QueuePlacement
from src.modules.fulfillment.domain.services.scheduling.walk_rules import behind_kept_reason
from src.modules.fulfillment.domain.services.scheduling.walk_rules import first_kept_crossing
from src.modules.fulfillment.domain.services.scheduling.walk_rules import is_running_order
from src.modules.fulfillment.domain.services.scheduling.walk_rules import place_on_queue

# A machine without a planning row: full tending, nothing unattended, no
# margin.
_NEUTRAL_MACHINE = MachinePlanningRow(
    tending_load=100.0,
    default_unattended_share=0.0,
    plannable_share=100.0,
    unattended_weekly_hours={},
)


@dataclass(frozen=True)
class PhasedResult:
    """A queued order placed by its phases: the placement as the walk's
    readers take it, and the order's record. `placement` is undated when a
    phase found no people's minutes."""

    placement: QueuePlacement
    people: OrderPeople | None
    no_crew_hours: bool = False
    ledger: Ledger | None = None


class PeopleRun:
    def __init__(
        self,
        planning: EnginePlanning,
        machine_calendars: Mapping[int, MachineCalendar],
        manual_calendar: MachineCalendar,
        now: datetime,
    ) -> None:
        self._planning = planning
        self._source = PeopleSource(planning)
        self._ledger = Ledger(self._source)
        self._calendars = machine_calendars
        self._manual_calendar = manual_calendar
        self._now = now
        self._unattended = {
            machine_id: with_unattended_hours(
                calendar, self._row(machine_id).unattended_weekly_hours
            )
            for machine_id, calendar in machine_calendars.items()
        }
        self._orders: dict[int, OrderPeople] = {}
        self._no_crew_hours: set[int] = set()

    def _row(self, machine_id: int) -> MachinePlanningRow:
        return self._planning.machines.get(machine_id, _NEUTRAL_MACHINE)

    def _calendar(self, machine_id: int | None) -> MachineCalendar:
        return self._calendars[machine_id] if machine_id is not None else self._manual_calendar

    def specs(
        self, ctx: OrderSchedulingContext, machine_id: int | None
    ) -> tuple[PhaseSpec, ...] | None:
        """The order's phases on the machine, or on no machine for manual
        work; None when the planning inputs hold no steps for it. A running
        order's setup is done."""
        order = self._planning.orders.get(ctx.order_id)
        if order is None or not order.steps:
            return None
        row = self._row(machine_id) if machine_id is not None else None
        specs = phase_specs(order.steps, row, self._source, stretch=True)
        if is_running_order(ctx):
            specs = tuple(spec for spec in specs if spec.kind != "setup")
        return specs

    # ── kept windows, before anything else draws ────────────────────────

    def account(
        self,
        ctx: OrderSchedulingContext,
        machine_id: int | None,
        start: datetime | None,
        end: datetime | None,
        *,
        kept: bool = True,
    ) -> None:
        """Draws a dated window's people minutes as far as the buckets hold
        them; the rest is the window's overload."""
        if start is None or end is None:
            return
        specs = self.specs(ctx, machine_id)
        if specs is None:
            return
        self._orders[ctx.order_id] = account_window(
            ctx.order_id,
            machine_id,
            (start, end),
            specs,
            self._calendar(machine_id),
            self._source,
            self._ledger,
            self._now,
            kept=kept,
        )

    # ── queued orders ───────────────────────────────────────────────────

    def place(
        self,
        ctx: OrderSchedulingContext,
        machine_id: int | None,
        cursor: datetime | None,
        *,
        kept: Sequence[KeptWindow] = (),
        commit: bool = True,
    ) -> PhasedResult:
        """Places a queued order on its machine, or as manual work, from the
        start the walk's rules give it, around the machine's `kept` windows.
        Waiting for people can stretch the phases into a kept window, and
        then the order starts again after it. With `commit` False the draws
        stay in the returned ledger, for a pool's trial on each member."""
        calendar = self._calendar(machine_id)
        placement = place_on_queue(ctx, cursor, calendar, self._now, kept)
        specs = self.specs(ctx, machine_id)
        if specs is None or placement.planned_start is None:
            return PhasedResult(placement, None)
        unattended = (
            self._unattended[machine_id] if machine_id is not None else self._manual_calendar
        )
        while True:
            assert placement.planned_start is not None
            ledger = self._ledger.child()
            try:
                phased = place_phases(
                    placement.planned_start, specs, calendar, unattended, self._source, ledger
                )
            except NoCrewHoursError:
                undated = replace(
                    placement, planned_start=None, planned_end=None, next_cursor=cursor
                )
                lacking = PhasedResult(undated, None, no_crew_hours=True)
                if commit:
                    self.keep(ctx, lacking)
                return lacking
            crossing = first_kept_crossing(kept, ctx.order_id, phased.start, phased.end)
            if crossing is None:
                break
            # Every retry starts after a kept window, so the loop ends.
            placement = replace(
                place_on_queue(ctx, crossing.end, calendar, self._now, kept),
                reason=behind_kept_reason(crossing),
            )
            if placement.planned_start is None:
                return PhasedResult(placement, None)
        people = OrderPeople(
            ctx.order_id,
            machine_id,
            False,
            phased.phases,
            (),
            waited=phased.waited,
        )
        dated = replace(
            placement,
            planned_start=phased.start,
            planned_end=phased.end,
            next_cursor=phased.end,
        )
        result = PhasedResult(dated, people, ledger=ledger)
        if commit:
            self.keep(ctx, result)
        return result

    def keep(self, ctx: OrderSchedulingContext, result: PhasedResult) -> None:
        """Records a placement and commits its draws."""
        if result.no_crew_hours:
            self._no_crew_hours.add(ctx.order_id)
            return
        if result.people is None:
            return
        assert result.ledger is not None
        self._orders[ctx.order_id] = replace(result.people, draws=result.ledger.drawn())
        result.ledger.commit()

    def best_member(
        self,
        ctx: OrderSchedulingContext,
        members: Mapping[int, MachineCalendar],
        cursors: Mapping[int, datetime | None],
        kept: Mapping[int, Sequence[KeptWindow]],
    ) -> tuple[int, PhasedResult]:
        """The pool member the order finishes earliest on with its people,
        the first member on a tie, as best_member_placement chooses
        without them. An undated trial says no working time only when no
        member has any."""
        best_id: int | None = None
        best: PhasedResult | None = None
        idle = True
        for member_id in members:
            trial = self.place(
                ctx, member_id, cursors.get(member_id), kept=kept.get(member_id, ()), commit=False
            )
            idle = idle and trial.placement.no_working_time
            end = trial.placement.planned_end
            if best is None or (
                end is not None
                and (best.placement.planned_end is None or end < best.placement.planned_end)
            ):
                best_id, best = member_id, trial
        assert best_id is not None and best is not None
        if best.placement.planned_end is None:
            best = replace(best, placement=replace(best.placement, no_working_time=idle))
        return best_id, best

    def record_of(self, order_id: int) -> OrderPeople | None:
        return self._orders.get(order_id)

    def lacks_crew_hours(self, order_id: int) -> bool:
        return order_id in self._no_crew_hours

    def record(self) -> PeopleRecord:
        return PeopleRecord(dict(sorted(self._orders.items())), frozenset(self._no_crew_hours))
