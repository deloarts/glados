"""
The schedule board's cache of the engine's dating in the experimental
scheduler mode. The board dates on every read, and in the experimental mode
that is the constructive engine; the cache keeps the last dating for as long
as nothing it read can have changed, so a busy capacity view costs one run
per minute and per write rather than one per request.

An entry is valid for one key: the schedule generation sampled before the
reads, since every write that can move a date draws a new one; the minute of
the moment the engine dated from, since the dates of running orders follow
the clock; the scheduler mode; and the plan with people setting. It holds
everything the board builds its rows from, the walk's inputs, the result,
and the active machines and pools, because creating a machine draws no
generation and a fresh machine list read against cached calendars would not
match. A failed engine run is cached too, together with the walk's result
that stood in for it, so a failing engine is not run again on every read.

The cache lives in the process. A slow reader may overwrite a newer entry
and two readers that miss together both date; neither costs more than the
board did before the cache. Readers never change an entry.
"""

from dataclasses import dataclass
from datetime import datetime

from src.modules.fulfillment.application.use_cases.production_schedule._walk_inputs import (
    ScheduleWalkInputs,
)
from src.modules.fulfillment.application.use_cases.production_schedule.engine_dating import DatedBy
from src.modules.fulfillment.application.use_cases.production_schedule.engine_dating import (
    EngineFailure,
)
from src.modules.fulfillment.domain.entities.machine_pool import MachinePool
from src.modules.fulfillment.domain.entities.production_machine import ProductionMachine
from src.modules.fulfillment.domain.services.scheduling import ScheduleWalkResult
from src.modules.fulfillment.domain.value_objects.plan_kind import SchedulerMode

BoardCacheKey = tuple[int, datetime, SchedulerMode, bool]


@dataclass(frozen=True)
class BoardDating:
    """One dating of the board: what it read, the dates, who dated them,
    and the engine's failure when the walk stood in for it."""

    now: datetime
    machines: list[ProductionMachine]
    pools: list[MachinePool]
    inputs: ScheduleWalkInputs
    result: ScheduleWalkResult
    dated_by: DatedBy
    engine_failure: EngineFailure | None


class BoardEngineCache:
    def __init__(self) -> None:
        self._key: BoardCacheKey | None = None
        self._dating: BoardDating | None = None

    def get(self, key: BoardCacheKey) -> BoardDating | None:
        return self._dating if self._key == key else None

    def put(self, key: BoardCacheKey, dating: BoardDating) -> None:
        self._key, self._dating = key, dating

    def clear(self) -> None:
        self._key, self._dating = None, None


def cache_key(
    generation: int, now: datetime, mode: SchedulerMode, plan_with_people: bool
) -> BoardCacheKey:
    """The key of a dating from `now`, to the minute."""
    return generation, now.replace(second=0, microsecond=0), mode, plan_with_people


# The one cache of the process.
board_engine_cache = BoardEngineCache()
