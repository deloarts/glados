"""Web responses of the latest shadow run (application/dto/shadow_comparison_dto.py)."""

from datetime import datetime
from typing import Literal

from pydantic import Field

from src.modules.fulfillment.domain.value_objects.plan_kind import SchedulerMode
from src.modules.platform.adapters.inbound.api.schemas.base import ResponseModel


class ShadowScoreResponse(ResponseModel):
    late_orders: int
    late_lot_days: int
    undated_orders: int
    overlaps: int
    violations: int
    # The people terms, once a crew exists; absent in runs before people.
    people_overload_minutes: int | None = None
    people_overloaded_orders: int | None = None
    people_waiting_orders: int | None = None
    no_crew_hours_orders: int | None = None


class ShadowDifferenceResponse(ResponseModel):
    orders: int
    moved: int
    dated_only_in_reference: int
    dated_only_in_candidate: int
    started_earlier: int
    started_later: int
    largest_shift_minutes: int
    mean_shift_minutes: float
    lots_finishing_earlier: int
    lots_finishing_later: int


class ShadowViolationResponse(ResponseModel):
    scheduler: Literal["walk", "engine", "engine_with_people"]
    order_id: int
    rule: str
    other_order_id: int | None = None


class ShadowFailureResponse(ResponseModel):
    kind: Literal["deadlock", "time_budget", "error"]
    order_ids: list[int] = Field(default_factory=list)


class ShadowRunResponse(ResponseModel):
    created: datetime
    trigger: Literal["nightly", "auto_plan"]
    engine_version: str
    orders: int
    run_time_ms: int
    walk: ShadowScoreResponse
    engine: ShadowScoreResponse | None = None
    comparison: ShadowDifferenceResponse | None = None
    # The engine's run with people; absent in runs before people.
    engine_with_people: ShadowScoreResponse | None = None
    comparison_with_people: ShadowDifferenceResponse | None = None
    violations: list[ShadowViolationResponse] = Field(default_factory=list)
    failure: ShadowFailureResponse | None = None
    failure_with_people: ShadowFailureResponse | None = None


class ShadowComparisonResponse(ResponseModel):
    mode: SchedulerMode
    latest: ShadowRunResponse | None = None
