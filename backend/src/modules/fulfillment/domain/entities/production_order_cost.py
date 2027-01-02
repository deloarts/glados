"""
What one completed production order cost, machine and labour apart. The row
is frozen: it holds the rates, the persons and the tending load it was
computed with, so a later rate never changes what finished work cost. When
the order's actual time changes, the row is marked superseded and a new one
takes its place.
"""

from dataclasses import dataclass
from datetime import datetime

from src.shared_kernel.domain.entities.base import Entity


@dataclass(frozen=True)
class CostTerms:
    """What a minute of work on an order is charged with."""

    # Empty for work without a machine, which has no machine cost.
    machine_rate_id: int | None
    machine_hourly: int  # net cents
    labour_rate_id: int
    labour_hourly: int  # net cents for one person
    tending_load: float  # percent of a person bound while attended
    persons: float


@dataclass(frozen=True)
class WorkMinutes:
    setup: float
    attended: float
    unattended: float
    # True when the order has no assessment, so the split follows the
    # planned unattended share and setup counts as attended.
    split_estimated: bool


@dataclass(frozen=True)
class CostParts:
    """Net cents, each part rounded on its own. Unattended work binds
    nobody, so it has no labour part."""

    machine_setup: int
    machine_attended: int
    machine_unattended: int
    labour_setup: int
    labour_attended: int

    @property
    def machine(self) -> int:
        return self.machine_setup + self.machine_attended + self.machine_unattended

    @property
    def labour(self) -> int:
        return self.labour_setup + self.labour_attended

    @property
    def total(self) -> int:
        return self.machine + self.labour


@dataclass
class ProductionOrderCost(Entity):
    # None once the order is gone; the number stays as a snapshot.
    production_order_id: int | None
    production_order_number: str
    sample_id: int
    project_id: int | None
    made_item_id: int | None
    machine_id: int | None
    terms: CostTerms
    minutes: WorkMinutes
    parts: CostParts
    completed_at: datetime
    created: datetime
    superseded_at: datetime | None = None
