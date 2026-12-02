"""
Results of the learned estimates: a prediction per position, order or
process group, the KPI report and a project's time against what was sold.
"""

from pydantic import BaseModel
from pydantic import Field

from src.modules.fulfillment.domain.value_objects.learning import EstimateSource
from src.modules.fulfillment.domain.value_objects.learning import LearningLevel
from src.modules.fulfillment.domain.value_objects.learning import LearningMode
from src.modules.fulfillment.domain.value_objects.production_status import ComplexityClass


class LearnedEstimateResult(BaseModel):
    source: EstimateSource
    level: LearningLevel
    factor: float
    samples: int
    estimate_minutes: float | None
    learned_minutes: float | None
    spread: float | None


class LearnedPositionEstimateResult(BaseModel):
    lot_position_id: int
    estimate: LearnedEstimateResult


class LotLearnedEstimatesResult(BaseModel):
    mode: LearningMode
    positions: list[LearnedPositionEstimateResult] = Field(default_factory=list)


class OrderLearnedEstimateResult(BaseModel):
    mode: LearningMode
    estimate: LearnedEstimateResult | None = None


class LearnedProcessGroupEstimateResult(BaseModel):
    group_index: int
    estimate: LearnedEstimateResult


class MadeItemLearnedEstimatesResult(BaseModel):
    mode: LearningMode
    groups: list[LearnedProcessGroupEstimateResult] = Field(default_factory=list)


class SourceAccuracyResult(BaseModel):
    source: EstimateSource
    samples: int
    factor: float | None
    median_ratio: float | None
    spread: float | None


class ComplexityPairResult(BaseModel):
    expected: ComplexityClass
    assessed: ComplexityClass
    count: int


class InspectionMinutesResult(BaseModel):
    inspection_method_id: int
    samples: int
    median_minutes_per_piece: float | None
    median_setup_minutes: float | None


class LearningReportResult(BaseModel):
    mode: LearningMode
    samples: int
    sources: list[SourceAccuracyResult] = Field(default_factory=list)
    complexity: list[ComplexityPairResult] = Field(default_factory=list)
    inspection: list[InspectionMinutesResult] = Field(default_factory=list)


class ProjectTimeAgainstSoldResult(BaseModel):
    project_id: int
    # Booked minutes of the project's completed orders, fabrication and
    # inspection apart, against the minutes sold for each.
    production_minutes: float
    production_budget_minutes: int | None
    qa_minutes: float
    qa_budget_minutes: int | None
    completed_orders: int
