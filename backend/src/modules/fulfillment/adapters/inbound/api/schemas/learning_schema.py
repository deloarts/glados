"""
HTTP response schemas of the learned estimates.
"""

from pydantic import Field

from src.modules.fulfillment.domain.value_objects.learning import EstimateSource
from src.modules.fulfillment.domain.value_objects.learning import LearningLevel
from src.modules.fulfillment.domain.value_objects.learning import LearningMode
from src.modules.fulfillment.domain.value_objects.production_status import ComplexityClass
from src.modules.platform.adapters.inbound.api.schemas.base import ResponseModel


class LearnedEstimateResponse(ResponseModel):
    # Where the learned value comes from and how far it reaches.
    source: EstimateSource
    level: LearningLevel
    # Actual over estimate; minutes per piece for the source "none".
    factor: float
    samples: int
    # The source's estimate and the learned one, in minutes; the learned one
    # is null while nothing is learned yet.
    estimate_minutes: float | None
    learned_minutes: float | None
    spread: float | None


class LearnedPositionEstimateResponse(ResponseModel):
    lot_position_id: int
    estimate: LearnedEstimateResponse


class LotLearnedEstimatesResponse(ResponseModel):
    mode: LearningMode
    positions: list[LearnedPositionEstimateResponse] = Field(default_factory=list)


class OrderLearnedEstimateResponse(ResponseModel):
    mode: LearningMode
    estimate: LearnedEstimateResponse | None = None


class LearnedProcessGroupEstimateResponse(ResponseModel):
    group_index: int
    estimate: LearnedEstimateResponse


class MadeItemLearnedEstimatesResponse(ResponseModel):
    mode: LearningMode
    groups: list[LearnedProcessGroupEstimateResponse] = Field(default_factory=list)


class SourceAccuracyResponse(ResponseModel):
    source: EstimateSource
    samples: int
    factor: float | None
    median_ratio: float | None
    spread: float | None


class ComplexityPairResponse(ResponseModel):
    expected: ComplexityClass
    assessed: ComplexityClass
    count: int


class InspectionMinutesResponse(ResponseModel):
    inspection_method_id: int
    samples: int
    median_minutes_per_piece: float | None
    median_setup_minutes: float | None


class LearningReportResponse(ResponseModel):
    mode: LearningMode
    samples: int
    sources: list[SourceAccuracyResponse] = Field(default_factory=list)
    complexity: list[ComplexityPairResponse] = Field(default_factory=list)
    inspection: list[InspectionMinutesResponse] = Field(default_factory=list)


class ProjectTimeAgainstSoldResponse(ResponseModel):
    project_id: int
    production_minutes: float
    production_budget_minutes: int | None
    qa_minutes: float
    qa_budget_minutes: int | None
    completed_orders: int
