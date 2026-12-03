"""The learning samples, and the reads the sync needs to find the orders
whose sample is missing, stale or no longer valid."""

from datetime import datetime
from typing import Protocol
from typing import runtime_checkable

from src.modules.fulfillment.domain.entities.learned_estimate_sample import LearnedEstimateSample


@runtime_checkable
class ILearnedEstimateSampleRepository(Protocol):
    async def get_active(self) -> list[LearnedEstimateSample]:
        """Every sample not superseded, excluded ones included."""
        ...

    async def get_active_by_project_ids(
        self, project_ids: list[int]
    ) -> list[LearnedEstimateSample]: ...

    async def get_active_by_order_ids(
        self, order_ids: list[int]
    ) -> list[LearnedEstimateSample]: ...

    async def add(self, sample: LearnedEstimateSample) -> LearnedEstimateSample: ...

    async def mark_superseded(self, sample_ids: list[int], at: datetime) -> None: ...

    async def get_completed_order_ids_without_sample(self, limit: int) -> list[int]:
        """Completed orders that have no active sample, oldest first."""
        ...

    async def get_sample_ids_of_reopened_orders(self) -> list[int]:
        """Active samples whose order is no longer completed, since a
        reversal sent it back to work."""
        ...

    async def get_order_ids_with_newer_assessment(self) -> list[int]:
        """Orders whose active assessment is younger than their active
        sample, so the sample measured them without it."""
        ...

    async def get_manual_order_ids_worked_between(
        self, start: datetime, end: datetime
    ) -> list[int]:
        """Orders without a machine whose booked work may overlap the span:
        started before its end, and not ended before its start."""
        ...
