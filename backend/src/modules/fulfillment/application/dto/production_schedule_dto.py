"""Read models and commands for the schedule board and Auto-Plan."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from datetime import datetime
from typing import Literal

from pydantic import BaseModel
from pydantic import Field

from src.modules.fulfillment.domain.services.scheduling.placement_reason import PlacementReasonKind

# ══════════════════════════════════════════════════════════════════════
# Schedule board
# ══════════════════════════════════════════════════════════════════════


class ScheduleBoardOrderResult(BaseModel):
    order_id: int
    production_order_number: str
    lot_id: int
    lot_number: str
    project_number: str
    made_item_id: int
    made_item_part_number: str
    made_item_revision: str
    quantity: float
    queue_sequence: int
    status: str
    pinned: bool
    planned_start: datetime | None
    planned_end: datetime | None
    # The working time the order is estimated to take, setup included.
    estimated_duration_minutes: int = 0
    lot_position_sequence: int
    lot_position_count: int
    conflicts: list[str] = Field(default_factory=list)
    machine_pool_id: int | None = None
    # Pool-assigned without a machine yet; its time is held provisionally
    # on trial_machine_id.
    is_floating: bool = False
    # A forecast only, never persisted onto the order.
    trial_machine_id: int | None = None
    # The day the floor was told; None while the order is provisional.
    committed_day: date | None = None
    # The two kinds of late, the committed one by the start shown here. The
    # target date is the one of the lot's promise.
    delivery_late: bool = False
    committed_day_late: bool = False
    delivery_target_date: date | None = None
    delivery_days_late: int | None = None
    # Whether the order's lot is released to the floor.
    lot_released: bool = True
    # The order's edit version, which a drop on the board sends back.
    edit_version: int = 0


class MachineCapacityDayResult(BaseModel):
    date: date
    booked_minutes: int
    available_minutes: int
    # A real overlap such as colliding pinned windows, not high utilization.
    overbooked_minutes: int = 0


class ScheduleBoardMachineResult(BaseModel):
    machine_id: int
    machine_internal_name: str
    orders: list[ScheduleBoardOrderResult] = Field(default_factory=list)
    capacity: list[MachineCapacityDayResult] = Field(default_factory=list)


class ScheduleBoardPoolResult(BaseModel):
    """A pool's combined available/booked time, rolled up from
    its member machines' own already-computed calendars (see
    GetScheduleBoard), plus every order currently tied to the pool
    (resolved or not) so a planner can see "12 items for pool Milling
    Machines" at a glance without drilling into each member machine."""

    pool_id: int
    pool_name: str
    machine_ids: list[int] = Field(default_factory=list)
    orders: list[ScheduleBoardOrderResult] = Field(default_factory=list)
    capacity: list[MachineCapacityDayResult] = Field(default_factory=list)


class CrewLoadWeekResult(BaseModel):
    week_start: date
    demand_minutes: int
    available_minutes: int


class CrewLoadShiftRowResult(BaseModel):
    """One shift of a crew; shift None holds demand outside every shift."""

    shift_id: int | None
    shift_name: str | None
    weeks: list[CrewLoadWeekResult] = Field(default_factory=list)


class CrewLoadCrewResult(BaseModel):
    crew_id: int
    crew_name: str
    rows: list[CrewLoadShiftRowResult] = Field(default_factory=list)
    four_weeks_demand_minutes: int
    four_weeks_available_minutes: int


class CrewLoadResult(BaseModel):
    """People's minutes against the work that needs them (crew_capacity.py):
    per crew, shift and week over the board's range, and over four weeks
    from today, which is what judges whether a crew keeps up."""

    weeks: list[date] = Field(default_factory=list)
    crews: list[CrewLoadCrewResult] = Field(default_factory=list)
    shop: list[CrewLoadWeekResult] = Field(default_factory=list)
    shop_four_weeks_demand_minutes: int = 0
    shop_four_weeks_available_minutes: int = 0
    # Demand of steps whose method no crew is qualified for, per week.
    uncovered: list[CrewLoadWeekResult] = Field(default_factory=list)
    people_without_shift: list[str] = Field(default_factory=list)


class ScheduleBoardResult(BaseModel):
    machines: list[ScheduleBoardMachineResult] = Field(default_factory=list)
    pools: list[ScheduleBoardPoolResult] = Field(default_factory=list)
    unassigned: list[ScheduleBoardOrderResult] = Field(default_factory=list)
    # Since when the stored planned dates await a background walk; the board
    # itself walks on read and is current. None when no walk is pending.
    stale_since: datetime | None = None
    crew_load: CrewLoadResult | None = None
    # The engine could not date the board, so it shows the stored dates.
    engine_failed: bool = False


# ══════════════════════════════════════════════════════════════════════
# Auto-planner
# ══════════════════════════════════════════════════════════════════════


class AutoPlanCommand(BaseModel):
    machine_ids: list[int] | None = None  # None = every machine
    lot_id: int | None = None  # optionally scope to one lot's orders only
    # The run options are described in docs/reference/scheduling.md.
    assign_machines: bool = False
    planning_level: Literal["machines", "pools"] = "machines"
    overwrite_pinned: bool = False
    exclude_todays_planned: bool = True
    # Lets the run move committed orders too; the review lists every
    # commitment it breaks.
    replan_committed: bool = False
    # Overrides the global response-time buffer for this run only.
    response_time_days: int | None = Field(default=None, ge=0)


class AutoPlanOrderDiff(BaseModel):
    order_id: int
    production_order_number: str
    lot_number: str
    made_item_part_number: str
    made_item_revision: str
    before_machine_id: int | None
    after_machine_id: int | None
    # → MachinePool, so the diff table can show a pool move.
    before_machine_pool_id: int | None = None
    after_machine_pool_id: int | None = None
    before_queue_sequence: int
    after_queue_sequence: int
    before_planned_start: datetime | None
    before_planned_end: datetime | None
    after_planned_start: datetime | None
    after_planned_end: datetime | None
    conflicts: list[str] = Field(default_factory=list)


class AutoPlanSkippedOrder(BaseModel):
    """One candidate AutoPlan's placement loop declined to place, see
    AutoPlanSkipReason for the possible reasons. Distinct from the
    skipped_pinned_or_in_progress/skipped_todays_planned counters below:
    those are anchors that were never candidates at all, this is a real
    candidate the loop considered and could not place."""

    order_id: int
    production_order_number: str
    lot_number: str
    made_item_part_number: str
    made_item_revision: str
    reason: str  # AutoPlanSkipReason


# The board column an order sits in, as the queue board groups it.
BoardColumn = Literal["machine", "pool", "manual", "inspection", "unassigned"]


class RedatedOrderReason(BaseModel):
    """Why the walk dated a re-dated order where it did
    (scheduling.PlacementReason), with what it refers to resolved for the
    planner. Each field is set only for the kinds that name it."""

    kind: PlacementReasonKind
    day: date | None = None
    moment: datetime | None = None
    # queue: the order ahead on the queue, and when it runs, its progress.
    previous_order_id: int | None = None
    previous_order_number: str | None = None
    previous_running: bool = False
    previous_overrun: bool = False
    previous_pieces_processed: float | None = None
    previous_quantity: float | None = None
    # predecessor and order_line: the earlier position, its latest order and
    # the method of its last step, whose wait it is.
    predecessor_sequence: int | None = None
    predecessor_order_number: str | None = None
    method_name: dict[str, str] = Field(default_factory=dict)
    wait_after_minutes: int = 0
    # order_line: the line and the day it is expected, late once passed,
    # the day it arrived once it did, or the forecast without a supplier date.
    order_item_id: int | None = None
    expected_date: date | None = None
    late: bool = False
    arrived: bool = False
    forecast: bool = False
    response_time_days: int = 0
    # in_progress: the order's own progress.
    pieces_processed: float | None = None
    quantity: float | None = None
    overrun: bool = False


class RedatedOrder(BaseModel):
    """An open order the walk after Auto-Plan moved to another day without
    Auto-Plan placing it, with its window before and after the walk."""

    order_id: int
    production_order_number: str
    lot_id: int | None
    lot_number: str
    made_item_part_number: str
    made_item_revision: str
    column: BoardColumn
    machine_id: int | None
    machine_pool_id: int | None
    before_planned_start: datetime | None
    before_planned_end: datetime | None
    after_planned_start: datetime | None
    after_planned_end: datetime | None
    reason: RedatedOrderReason | None = None


class PromiseChangeDto(BaseModel):
    """How a lot's or a project's promise would change if a draft were
    written: its stored status and forecast finish against the draft's."""

    id: int
    number: str
    target_date: date | None
    before_status: str | None
    after_status: str
    before_finish: datetime | None
    after_finish: datetime | None
    # The project of a lot's change; None on a project's own change.
    project_number: str | None
    turns: bool


class CommitmentChangeDto(BaseModel):
    """A committed order whose forecast the draft changes: its committed
    day, its start before and after, and whether the draft moves it to
    another machine or pool."""

    order_id: int
    production_order_number: str
    lot_number: str
    made_item_part_number: str
    made_item_revision: str
    committed_day: date
    before_planned_start: datetime | None
    after_planned_start: datetime | None
    moved: bool


class AutoPlanDraftDto(BaseModel):
    """A draft that waits for its review: nothing of it is written until a
    planner confirms it. The lots and projects are the ones whose promise
    it would change."""

    id: str
    expires_at: datetime
    lots: list[PromiseChangeDto] = Field(default_factory=list)
    projects: list[PromiseChangeDto] = Field(default_factory=list)
    # The committed orders the draft shifts within their committed day,
    # and those whose commitment it breaks.
    shifted_commitments: list[CommitmentChangeDto] = Field(default_factory=list)
    broken_commitments: list[CommitmentChangeDto] = Field(default_factory=list)


class AutoPlanResult(BaseModel):
    proposals: list[AutoPlanOrderDiff] = Field(default_factory=list)
    skipped_pinned_or_in_progress: int = 0
    skipped_todays_planned: int = 0
    # Committed orders the run left in place, since it does not re-plan
    # the committed horizon.
    skipped_committed: int = 0
    skipped: list[AutoPlanSkippedOrder] = Field(default_factory=list)
    # The orders the draft would move to another day without placing them,
    # and how many other open orders keep their day.
    redated: list[RedatedOrder] = Field(default_factory=list)
    kept_day: int = 0
    # The draft, dated by the engine and written only once a planner
    # confirms it.
    draft: AutoPlanDraftDto


class AutoPlanConfirmResult(BaseModel):
    """A confirmed draft: the placements written."""

    written: int


# ══════════════════════════════════════════════════════════════════════
# Auto-planner live progress (SSE). Plain dataclasses, because the stream
# endpoint serializes them directly without pydantic validation.
# ══════════════════════════════════════════════════════════════════════


@dataclass
class AutoPlanProgressOrder:
    order_id: int
    production_order_number: str
    lot_number: str
    made_item_part_number: str
    made_item_revision: str
    placed: bool
    before_machine_id: int | None
    after_machine_id: int | None
    before_machine_pool_id: int | None
    after_machine_pool_id: int | None
    # AutoPlanSkipReason, only ever set on a placed=False frame (None on a
    # placed=True one, and on the manual-step pools-mode skip, which isn't
    # a reported AutoPlanSkippedOrder case, see AutoPlan._place_candidates).
    reason: str | None = None


# The phases an auto-plan run reports in its progress events and status.
AutoPlanStage = Literal[
    "preparing", "loading_orders", "scoring", "placing", "recomputing", "finalizing"
]


@dataclass
class AutoPlanProgress:
    stage: AutoPlanStage
    current: int | None = None
    total: int | None = None
    order: AutoPlanProgressOrder | None = None


AutoPlanProgressCallback = Callable[[AutoPlanProgress], None]
