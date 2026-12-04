"""
The latest shadow run as the KPI tab reads it: the scheduler mode, and the
run's scores of both schedulers, their comparison, the validator's findings
and an engine failure.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel
from pydantic import Field

from src.modules.fulfillment.domain.value_objects.plan_kind import SchedulerMode


class ShadowScoreResult(BaseModel):
    late_orders: int
    late_lot_days: int
    undated_orders: int
    overlaps: int
    violations: int


class ShadowDifferenceResult(BaseModel):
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


class ShadowViolationResult(BaseModel):
    scheduler: Literal["walk", "engine"]
    order_id: int
    rule: str
    other_order_id: int | None = None


class ShadowFailureResult(BaseModel):
    kind: Literal["deadlock", "time_budget", "error"]
    order_ids: list[int] = Field(default_factory=list)


class ShadowRunResult(BaseModel):
    created: datetime
    trigger: Literal["nightly", "auto_plan"]
    engine_version: str
    orders: int
    run_time_ms: int
    walk: ShadowScoreResult
    engine: ShadowScoreResult | None = None
    comparison: ShadowDifferenceResult | None = None
    violations: list[ShadowViolationResult] = Field(default_factory=list)
    failure: ShadowFailureResult | None = None


class ShadowComparisonResult(BaseModel):
    mode: SchedulerMode
    latest: ShadowRunResult | None = None
