"""
Repository interface for recorded production plans, with their order and
lot rows. A plan is written once and read or purged as a whole.
"""

from datetime import date
from datetime import datetime
from typing import Protocol
from typing import runtime_checkable

from src.modules.fulfillment.domain.entities.production_plan import ProductionPlan
from src.modules.fulfillment.domain.services.commitment_rules import Resource
from src.modules.fulfillment.domain.value_objects.plan_kind import PlanKind


@runtime_checkable
class IProductionPlanRepository(Protocol):
    async def add(self, plan: ProductionPlan) -> ProductionPlan:
        """Records the plan with its rows. A second baseline for the same day
        violates the one-baseline-per-day index."""
        ...

    async def get_by_day(self, kind: PlanKind, plan_day: date) -> ProductionPlan | None:
        """The plan of `kind` recorded for the day, with its rows, or None.
        For a kind with several plans a day, the latest one."""
        ...

    async def exists_for(self, kind: PlanKind, plan_day: date) -> bool: ...

    async def get_latest(self, kind: PlanKind) -> ProductionPlan | None:
        """The latest plan of `kind` without its rows and without its stored
        snapshot, or None."""
        ...

    async def last_commits(self) -> dict[Resource, datetime]:
        """When a committed plan last recorded an order on each machine or
        pool, or of manual work, the newest commit per resource. An amendment
        records one edited order and rolls nothing forward, so it does not
        count."""
        ...

    async def delete_before(self, plan_day: date) -> int:
        """Deletes every plan of a day before `plan_day` with its rows and
        returns how many plans it deleted. A plan an open order is still
        committed under is kept, since the order reads its commitment there;
        a lot promise only loses its reference."""
        ...
