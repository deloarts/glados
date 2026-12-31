"""
HTTP schemas for the ProductionOrder aggregate (INTERNAL LotPositions).
Mirrors production_lot_schema.py's conventions.
"""

from datetime import date
from datetime import datetime
from typing import Literal

from fastapi import Query
from pydantic import AwareDatetime
from pydantic import BaseModel
from pydantic import Field
from pydantic import field_validator
from pydantic import model_validator

from src.modules.catalogue.domain.value_objects.step_role import StepRole
from src.modules.fulfillment.domain.services.manufacturing_assessment_rules import (
    assessed_minutes_refusal,
)
from src.modules.fulfillment.domain.value_objects.interruption_reason import InterruptionReason
from src.modules.fulfillment.domain.value_objects.lot_origin_disposition import LotOriginDisposition
from src.modules.fulfillment.domain.value_objects.pause_cause import PauseCause
from src.modules.fulfillment.domain.value_objects.production_status import ComplexityClass
from src.modules.fulfillment.domain.value_objects.production_status import ProductionOrderStatus
from src.modules.fulfillment.domain.value_objects.production_status import UrgencyClass
from src.modules.fulfillment.domain.value_objects.schedule_conflict import ScheduleConflictReason
from src.modules.fulfillment.domain.value_objects.scrap_reason import ScrapReason
from src.modules.fulfillment.ports.outbound.repositories.production_order_repository import (
    ProductionOrderFilterDto,
)
from src.modules.platform.adapters.inbound.api.schemas.base import EntityResponse
from src.modules.platform.adapters.inbound.api.schemas.base import NonBlankReason
from src.modules.platform.adapters.inbound.api.schemas.base import ResponseModel
from src.modules.platform.adapters.inbound.api.schemas.pagination_schema import PageParams
from src.modules.platform.adapters.inbound.api.schemas.quantity_fields import EstimateMinutes
from src.modules.platform.adapters.inbound.api.schemas.quantity_fields import NonNegativeQuantity
from src.modules.platform.adapters.inbound.api.schemas.quantity_fields import PositiveQuantity
from src.modules.platform.adapters.inbound.api.schemas.quantity_fields import Quantity
from src.modules.platform.adapters.inbound.api.schemas.quantity_fields import WholeEstimateMinutes
from src.modules.platform.adapters.inbound.api.schemas.user_schema import PublicUserResponse
from src.modules.platform.domain.services.quantities import quantity_eq
from src.shared_kernel.domain.value_objects.lifecycle_action import LifecycleAction

# ══════════════════════════════════════════════════════════════════════
# Requests
# ══════════════════════════════════════════════════════════════════════


class AssignInternalPositionOrderInputRequest(BaseModel):
    machine_id: int | None = Field(default=None, gt=0)
    machine_pool_id: int | None = Field(default=None, gt=0)
    quantity: PositiveQuantity

    @model_validator(mode="after")
    def validate_target(self) -> "AssignInternalPositionOrderInputRequest":
        if self.machine_id is not None and self.machine_pool_id is not None:
            raise ValueError("machine_id and machine_pool_id are mutually exclusive.")
        return self


class AssignInternalPositionRequest(BaseModel):
    orders: list[AssignInternalPositionOrderInputRequest] = Field(..., min_length=1)


class SplitProductionOrderRequest(BaseModel):
    quantities: list[Quantity] = Field(..., min_length=2)


class MergeProductionOrdersRequest(BaseModel):
    production_order_ids: list[int] = Field(..., min_length=2)
    # The edit version read of every order merged, keyed by its id; an
    # order that moved since answers 409.
    expected_edit_versions: dict[int, int]

    @model_validator(mode="after")
    def validate_versions(self) -> "MergeProductionOrdersRequest":
        if set(self.expected_edit_versions) != set(self.production_order_ids):
            raise ValueError("expected_edit_versions must name every order merged.")
        return self


class ReorderProductionOrdersRequest(BaseModel):
    ordered_production_order_ids: list[int] = Field(..., min_length=1)


class ReassignProductionOrderMachineRequest(BaseModel):
    machine_id: int | None = Field(default=None, gt=0)
    machine_pool_id: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def validate_target(self) -> "ReassignProductionOrderMachineRequest":
        if self.machine_id is not None and self.machine_pool_id is not None:
            raise ValueError("machine_id and machine_pool_id are mutually exclusive.")
        return self


class PlaceProductionOrderRequest(BaseModel):
    """A drop on the planning board: a machine, or neither for manual work,
    with the day the order starts on, or a pool without a day."""

    machine_id: int | None = Field(default=None, gt=0)
    machine_pool_id: int | None = Field(default=None, gt=0)
    day: date | None = None
    # The place in the target queue the order goes back to, as taking a move
    # back sends it. When another order holds it, the order goes to the end.
    queue_sequence: int | None = Field(default=None, gt=0)
    # The edit version read; a row that moved since answers 409.
    expected_edit_version: int

    @model_validator(mode="after")
    def validate_target(self) -> "PlaceProductionOrderRequest":
        if self.machine_id is not None and self.machine_pool_id is not None:
            raise ValueError("machine_id and machine_pool_id are mutually exclusive.")
        if (self.machine_pool_id is None) != (self.day is not None):
            raise ValueError("day is given exactly when the target is not a machine pool.")
        return self


class SetExpectedSetupRequest(BaseModel):
    """The setup expected for the order's run in minutes, at most a day;
    null clears it."""

    expected_setup_minutes: int | None = Field(default=None, ge=0, le=24 * 60)
    # The edit version read; a row that moved since answers 409.
    expected_edit_version: int


class UpdateProductionOrderRequest(BaseModel):
    priority: UrgencyClass | None = None
    pinned: bool | None = None
    not_before: date | None = None
    estimated_duration_minutes: WholeEstimateMinutes | None = None
    note: str | None = None
    planned_start: datetime | None = None
    planned_end: datetime | None = None
    recompute_planned_end: bool = False
    # The edit version read; a row that moved since answers 409.
    expected_edit_version: int

    @model_validator(mode="after")
    def validate_schedule(self) -> "UpdateProductionOrderRequest":
        if self.recompute_planned_end:
            if self.planned_start is None:
                raise ValueError("planned_start is required when recompute_planned_end is set.")
            if self.planned_end is not None:
                raise ValueError("planned_end must be omitted when recompute_planned_end is set.")
        elif (self.planned_start is None) != (self.planned_end is None):
            raise ValueError("planned_start and planned_end must be provided together.")
        elif self.planned_start and self.planned_end and self.planned_end <= self.planned_start:
            raise ValueError("planned_end must be after planned_start.")
        return self


class StartProductionOrderRequest(BaseModel):
    operator_id: int | None = None
    machine_id: int | None = Field(default=None, gt=0)


class PauseProductionOrderRequest(BaseModel):
    operator_id: int | None = None
    reason: str | None = None
    # Optional, picked from a fixed list next to the free-text reason.
    pause_cause: PauseCause | None = None


class CancelProductionOrderRequest(BaseModel):
    reason: str | None = None
    # The edit version read; a row that moved since answers 409.
    expected_edit_version: int


class ReverseCompletionRequest(BaseModel):
    """Why the completion is taken back, kept on the reversal and on the
    order's changelog."""

    reason: NonBlankReason = Field(..., max_length=500)


class RecordProductionOrderCompletionRequest(BaseModel):
    # The batch total: this completion covers `quantity` pieces.
    # quantity_accepted and quantity_rejected split this total for QA
    # processing. Both omitted defaults to accepted=quantity, rejected=0,
    # so a caller without QA needs neither.
    quantity: PositiveQuantity
    quantity_accepted: NonNegativeQuantity | None = None
    quantity_rejected: NonNegativeQuantity | None = None
    # Disposition of the rejected pieces, see the Command's own docstring
    # for why this isn't (and can't be) validated here at the schema
    # layer; the use case checks it once it knows whether this order's
    # position is an inspection one.
    quantity_rework: NonNegativeQuantity = 0
    quantity_scrap: NonNegativeQuantity = 0
    # Classified reason for the scrapped portion, optional on this QA/
    # inspection path. See ScrapProductionPiecesRequest for the
    # scrap-during-production path, where it's mandatory.
    scrap_reason: ScrapReason | None = None
    # Classified reason the rejected pieces of an inspection failed, kept
    # for the inspection report; ignored without rejected pieces.
    reject_reason: ScrapReason | None = None
    completion_date: date
    note: str | None = None
    operator_id: int | None = None

    @model_validator(mode="after")
    def default_and_validate_split(self) -> "RecordProductionOrderCompletionRequest":
        if self.quantity_accepted is None and self.quantity_rejected is None:
            self.quantity_accepted = self.quantity
            self.quantity_rejected = 0.0
            return self
        accepted = self.quantity_accepted if self.quantity_accepted is not None else 0.0
        rejected = self.quantity_rejected if self.quantity_rejected is not None else 0.0
        if not quantity_eq(accepted + rejected, self.quantity):
            raise ValueError(
                "quantity_accepted + quantity_rejected must equal quantity "
                f"({accepted!r} + {rejected!r} != {self.quantity!r})."
            )
        self.quantity_accepted = accepted
        self.quantity_rejected = rejected
        return self


class ScrapProductionPiecesRequest(BaseModel):
    quantity: PositiveQuantity
    reason: ScrapReason
    note: str | None = None
    create_replacement: bool = True
    operator_id: int | None = None
    # The edit versions read of the order and of its lot; a row that moved
    # since answers 409.
    expected_edit_version: int
    expected_lot_edit_version: int


class RecordManufacturingAssessmentRequest(BaseModel):
    # Decimal minutes with at most two places.
    actual_minutes_per_piece: EstimateMinutes
    actual_setup_minutes: WholeEstimateMinutes | None = None
    actual_unattended_share: float | None = Field(default=None, ge=0, le=100)
    complexity: ComplexityClass
    note: str | None = None

    @field_validator("actual_minutes_per_piece")
    @classmethod
    def _two_decimals(cls, value: float) -> float:
        refusal = assessed_minutes_refusal(value)
        if refusal is not None:
            raise ValueError(refusal)
        return value


class ProductionOrderFilterParams(PageParams):
    search: str | None = Query(default=None)
    status: ProductionOrderStatus | None = Query(default=None)
    statuses: list[ProductionOrderStatus] | None = Query(default=None)
    # Keeps orders last changed (or, never changed, created) at or after this
    # instant, so the queue board can ask for recently finished work only.
    changed_from: AwareDatetime | None = Query(default=None)
    machine_id: int | None = Query(default=None)
    lot_position_id: int | None = Query(default=None)
    lot_id: int | None = Query(default=None)
    # Keeps the orders whose position has a step of this role, so inspection
    # selects the inspections.
    step_role: StepRole | None = Query(default=None)
    # The production orders list. ids narrows it to the given orders, for
    # the live refetch of changed rows. The text filters are case-insensitive
    # substrings, item_text over the part number and article name, customer
    # over the lot project's customer. The planned range is inclusive tenant
    # days over the planned start.
    ids: list[int] | None = Query(default=None, max_length=500)
    priorities: list[UrgencyClass] | None = Query(default=None, max_length=10)
    machine_ids: list[int] | None = Query(default=None, max_length=200)
    machine_pool_ids: list[int] | None = Query(default=None, max_length=200)
    lot_number: str | None = Query(default=None, max_length=200)
    project_number: str | None = Query(default=None, max_length=200)
    customer: str | None = Query(default=None, max_length=200)
    item_text: str | None = Query(default=None, max_length=200)
    planned_start_from: date | None = Query(default=None)
    planned_start_to: date | None = Query(default=None)
    # One filter per column of the list. The text filters are substrings as
    # above: the order number, the item's part number and article name on
    # their own, the item's material, the order's note, and the lot's
    # material source by the two lines of its cell. ready_states matches
    # any of running, ready and not ready, ready by the stored readiness.
    # The method ids match any step of the order's position with one of the
    # fabrication or inspection methods. The ranges are inclusive; the
    # planned end range is tenant days like the planned start range.
    order_number: str | None = Query(default=None, max_length=200)
    item_part_number: str | None = Query(default=None, max_length=200)
    item_article_name: str | None = Query(default=None, max_length=200)
    material: str | None = Query(default=None, max_length=200)
    note: str | None = Query(default=None, max_length=200)
    source_dimension: str | None = Query(default=None, max_length=200)
    source_type: str | None = Query(default=None, max_length=200)
    ready_states: list[Literal["running", "ready", "not_ready"]] | None = Query(
        default=None, max_length=3
    )
    step_fabrication_method_ids: list[int] | None = Query(default=None, max_length=200)
    step_inspection_method_ids: list[int] | None = Query(default=None, max_length=200)
    quantity_min: float | None = Query(default=None, ge=0)
    quantity_max: float | None = Query(default=None, ge=0)
    estimated_minutes_min: int | None = Query(default=None, ge=0)
    estimated_minutes_max: int | None = Query(default=None, ge=0)
    planned_end_from: date | None = Query(default=None)
    planned_end_to: date | None = Query(default=None)
    # Keeps the orders late in any of the given ways: "delivery" when the lot
    # will miss its target date, "committed_day" when a committed order will
    # not start on its day.
    late_kinds: list[Literal["delivery", "committed_day"]] | None = Query(
        default=None, max_length=2
    )
    # Leaves out the queued and paused orders that the stored readiness says
    # Start would refuse.
    hide_not_ready: bool = Query(default=False)
    # Sorted on before order_by, so a group stays together across pages.
    # "planned" orders by the planned start, which serves a grouping by day,
    # week or month alike.
    group_by: (
        Literal[
            "lot",
            "project",
            "customer",
            "item",
            "machine",
            "pool",
            "priority",
            "status",
            "planned",
            "ready",
        ]
        | None
    ) = Query(default=None)
    # "late" puts the late orders first, then the planned start (undated
    # last) and the queue sequence; it ignores order_dir.
    order_by: (
        Literal[
            "id",
            "production_order_number",
            "created",
            "queue_sequence",
            "planned_start",
            "priority",
            "lot_number",
            "late",
        ]
        | None
    ) = Query(default=None)
    order_dir: Literal["asc", "desc"] | None = Query(default=None)

    @model_validator(mode="after")
    def validate_range_filters(self) -> "ProductionOrderFilterParams":
        for name, low, high in (
            ("quantity", self.quantity_min, self.quantity_max),
            ("estimated_minutes", self.estimated_minutes_min, self.estimated_minutes_max),
        ):
            if low is not None and high is not None and low > high:
                raise ValueError(f"{name}_min must not exceed {name}_max.")
        return self

    def to_dto(self) -> ProductionOrderFilterDto:
        return ProductionOrderFilterDto(**self.model_dump())


# ══════════════════════════════════════════════════════════════════════
# Responses
# ══════════════════════════════════════════════════════════════════════


class ProductionOrderCompletionResponse(EntityResponse):
    production_order_id: int
    quantity: float
    quantity_accepted: float
    quantity_rejected: float
    quantity_rework: float = 0.0
    quantity_scrap: float = 0.0
    scrap_reason: ScrapReason | None = None
    reject_reason: ScrapReason | None = None
    completion_date: date
    note: str | None
    operator_id: int
    operator: PublicUserResponse | None
    recorded_by_id: int
    recorded_by: PublicUserResponse | None
    created: datetime
    # Set on a reversal: the completion it takes back.
    reverses_completion_id: int | None = None
    # The machine the batch was booked on, empty for work without one.
    machine_id: int | None = None


class ProductionOrderInterruptionResponse(ResponseModel):
    paused_at: datetime
    resumed_at: datetime | None
    # Always set. Declared optional like the other lifecycle fields, so the
    # generated client type gains it without requiring it, as a default value
    # would make it required there.
    reason: InterruptionReason | None = None
    # The operator who paused the work, empty for a hold no one answers for.
    paused_operator_id: int | None = None
    # The cause picked for a manual pause, empty for a hold and a pause
    # without one.
    pause_cause: PauseCause | None = None


class ManufacturingAssessmentResponse(EntityResponse):
    production_order_id: int
    operator_id: int
    operator: PublicUserResponse | None
    actual_minutes_per_piece: float
    actual_setup_minutes: int | None
    actual_unattended_share: float | None = None
    complexity: ComplexityClass
    note: str | None
    created: datetime


class CreatedLotResponse(ResponseModel):
    id: int
    lot_number: str
    disposition: LotOriginDisposition


class ProductionOrderResponse(EntityResponse):
    created: datetime
    changed: datetime | None
    production_order_number: str
    status: ProductionOrderStatus
    # The lifecycle actions the reading user may take now, computed from the
    # aggregate's intent table; the client gates its buttons on them.
    actions: list[LifecycleAction] = Field(default_factory=list)
    priority: UrgencyClass
    pinned: bool
    queue_sequence: int
    quantity: float
    quantity_completed: float
    # Accepted and rejected pieces together, and the quantity left that a
    # completion may still book.
    quantity_processed: float
    quantity_open: float
    estimated_duration_minutes: int
    note: str | None
    planned_start: datetime | None
    planned_end: datetime | None
    not_before: date | None
    actual_start: datetime | None
    actual_end: datetime | None
    # Lifecycle intent, read-only.
    canceled_at: datetime | None = None
    edit_version: int = 0
    creator_id: int
    creator: PublicUserResponse | None
    changed_by_id: int | None
    changed_by: PublicUserResponse | None
    planned_by_id: int | None
    planned_by: PublicUserResponse | None
    started_operator_id: int | None = None
    started_operator: PublicUserResponse | None = None
    planned_end_at_start: datetime | None = None
    # Whether a planner committed the order, and the day the floor was told
    # it runs; a provisional order has neither.
    committed: bool = False
    committed_day: date | None = None
    # Whether the order's lot is released to the floor; the floor's lists
    # show an unreleased lot's orders last, marked.
    lot_released: bool = True
    # The setup expected for this run in minutes and the order that stood
    # before it on its machine when it was entered.
    expected_setup_minutes: int | None = None
    expected_setup_predecessor_order_id: int | None = None
    # Whether Start would accept the order, as the schedule walk last stored
    # it. It lags a commit by the walk and means something only for a queued
    # or paused order; it is what the production orders list filters, sorts
    # and groups on. can_start is the fresh value of the same rule.
    ready_to_start: bool = False
    machine_id: int | None
    machine_internal_name: str
    machine_pool_id: int | None = None
    machine_pool_name: str = ""
    lot_position_id: int
    lot_id: int
    lot_number: str
    made_item_part_number: str
    made_item_id: int
    made_item_revision: str
    made_item_material: str | None
    made_item_mass: int | None
    made_item_base_size: str | None
    lot_position_sequence: int
    lot_position_count: int
    completions: list[ProductionOrderCompletionResponse] = Field(default_factory=list)
    interruptions: list[ProductionOrderInterruptionResponse] = Field(default_factory=list)
    waiting_on_raw_material: bool = False
    # Delivery late: the order is open and its lot will miss its target date,
    # by the lot's promise. Committed day late: the order is committed, has
    # not started and will not start on that day.
    delivery_late: bool = False
    committed_day_late: bool = False
    delivery_target_date: date | None = None
    delivery_days_late: int | None = None
    can_start: bool = False
    conflicts: list[ScheduleConflictReason] = Field(default_factory=list)
    assessment: ManufacturingAssessmentResponse | None = None
    created_lots: list[CreatedLotResponse] = Field(default_factory=list)
