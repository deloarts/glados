"""The constructive engine's input.

A snapshot holds what one dating run reads: the machine, pool and manual
queues of order contexts, the calendars, the pool members, the orders without
a machine, and the moment the run treats as now. Beside them it holds the
engine's own planning inputs (planning.py). It is immutable, so the same
snapshot dated twice gives the same result.
"""

from collections.abc import Mapping
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from src.modules.fulfillment.domain.services.scheduling.engine.planning import EnginePlanning
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import MachineCalendar
from src.modules.fulfillment.domain.services.scheduling.walk_context import OrderSchedulingContext


@dataclass(frozen=True)
class EngineSnapshot:
    """One run's input. pool_members lists the machines of each pool, and a
    pool missing there leaves its orders unassigned."""

    machine_queues: Mapping[int, Sequence[OrderSchedulingContext]]
    machine_calendars: Mapping[int, MachineCalendar]
    pool_queues: Mapping[int, Sequence[OrderSchedulingContext]]
    pool_members: Mapping[int, Sequence[int]]
    manual_queue: Sequence[OrderSchedulingContext]
    manual_calendar: MachineCalendar
    unassigned: Sequence[OrderSchedulingContext]
    now: datetime
    planning: EnginePlanning | None = None

    def contexts(self) -> list[OrderSchedulingContext]:
        """Every order of the snapshot, machine queues first, then pools,
        manual work and the orders without a machine."""
        result: list[OrderSchedulingContext] = []
        for queue in self.machine_queues.values():
            result.extend(queue)
        for queue in self.pool_queues.values():
            result.extend(queue)
        result.extend(self.manual_queue)
        result.extend(self.unassigned)
        return result


def has_people(snapshot: EngineSnapshot) -> bool:
    """Whether the snapshot holds any crew to draw from."""
    return snapshot.planning is not None and bool(snapshot.planning.crews)
