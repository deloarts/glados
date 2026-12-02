"""
One completed production order as learning reads it: its key, how long it
actually took and every estimate it had when it completed. The estimates are
snapshotted because a lot step stays editable until its lot ends and a
planner may type an order's duration, so what was in force at completion is
not known later. A reversal of the final completion marks the sample
superseded, and the next final completion writes a new one.
"""

from dataclasses import dataclass
from datetime import datetime

from src.modules.fulfillment.domain.value_objects.learning import EstimateSource
from src.modules.fulfillment.domain.value_objects.learning import SampleExclusion
from src.modules.fulfillment.domain.value_objects.learning import SampleSource
from src.modules.fulfillment.domain.value_objects.production_status import ComplexityClass
from src.shared_kernel.domain.entities.base import Entity


def method_key(fabrication_method_id: int | None, inspection_method_id: int | None) -> str:
    """A step's method as a key part: "f12" for fabrication method 12,
    "i3" for inspection method 3."""
    if inspection_method_id is not None:
        return f"i{inspection_method_id}"
    return f"f{fabrication_method_id}"


@dataclass(frozen=True)
class SampleEstimates:
    """The estimates an order had at its final completion; None where a
    source had none. Setup and per piece in minutes, the planner's duration
    for the order's whole quantity."""

    pdm_setup_minutes: float | None = None
    pdm_minutes_per_piece: float | None = None
    glados_setup_minutes: float | None = None
    glados_minutes_per_piece: float | None = None
    budget_minutes_per_piece: float | None = None
    planner_minutes: float | None = None

    def total(self, source: EstimateSource, pieces: float, quantity: float) -> float | None:
        """The source's estimate for `pieces`; None without one. The source
        NONE counts pieces, so its ratio is plain minutes per piece."""
        if source == EstimateSource.PDM and self.pdm_minutes_per_piece is not None:
            return (self.pdm_setup_minutes or 0) + self.pdm_minutes_per_piece * pieces
        if source == EstimateSource.GLADOS and self.glados_minutes_per_piece is not None:
            return (self.glados_setup_minutes or 0) + self.glados_minutes_per_piece * pieces
        if source == EstimateSource.BUDGET and self.budget_minutes_per_piece is not None:
            return self.budget_minutes_per_piece * pieces
        if source == EstimateSource.PLANNER and self.planner_minutes is not None and quantity > 0:
            return self.planner_minutes * pieces / quantity
        if source == EstimateSource.NONE:
            return pieces
        return None

    def sources(self) -> list[EstimateSource]:
        """The sources present, NONE always among them."""
        return [s for s in EstimateSource if self.total(s, 1.0, 1.0) is not None]


@dataclass
class LearnedEstimateSample(Entity):
    # None once the order is gone; the number stays as a snapshot.
    production_order_id: int | None
    production_order_number: str
    project_id: int | None
    made_item_id: int | None
    part_number: str | None
    revision: str
    # The ordered methods of the order's position, as method_key gives them.
    method_keys: tuple[str, ...]
    # True when every step of the position is an inspection.
    is_inspection: bool
    expected_complexity: ComplexityClass | None
    assessed_complexity: ComplexityClass | None
    source: SampleSource
    # Setup and attended and unattended processing, known from an
    # assessment only; the total always.
    actual_setup_minutes: float | None
    actual_attended_minutes: float | None
    actual_unattended_minutes: float | None
    actual_total_minutes: float
    pieces: float
    quantity: float
    estimates: SampleEstimates
    completed_at: datetime
    created: datetime
    superseded_at: datetime | None = None
    exclusion: SampleExclusion | None = None

    @property
    def learnable(self) -> bool:
        return self.superseded_at is None and self.exclusion is None
