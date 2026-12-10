"""The constructive engine: dates a snapshot of the walk's inputs in one pass,
without people or with them, checks a schedule against the hard rules,
scores it and compares two schedules of one snapshot (repair.py, people.py,
people_run.py, validator.py, people_rules.py, score.py, people_score.py)."""

from src.modules.fulfillment.domain.services.scheduling.engine.people import PeopleRecord
from src.modules.fulfillment.domain.services.scheduling.engine.people_score import PeopleScore
from src.modules.fulfillment.domain.services.scheduling.engine.people_score import account_schedule
from src.modules.fulfillment.domain.services.scheduling.engine.people_score import has_people
from src.modules.fulfillment.domain.services.scheduling.engine.people_score import score_people
from src.modules.fulfillment.domain.services.scheduling.engine.repair import CONSTRUCTIVE_ENGINE
from src.modules.fulfillment.domain.services.scheduling.engine.repair import (
    CONSTRUCTIVE_ENGINE_VERSION,
)
from src.modules.fulfillment.domain.services.scheduling.engine.repair import EngineDeadlockError
from src.modules.fulfillment.domain.services.scheduling.engine.repair import EngineError
from src.modules.fulfillment.domain.services.scheduling.engine.repair import EngineRun
from src.modules.fulfillment.domain.services.scheduling.engine.repair import EngineTimeBudgetError
from src.modules.fulfillment.domain.services.scheduling.engine.repair import keeps_its_dates
from src.modules.fulfillment.domain.services.scheduling.engine.repair import repair_schedule
from src.modules.fulfillment.domain.services.scheduling.engine.repair import (
    repair_schedule_with_people,
)
from src.modules.fulfillment.domain.services.scheduling.engine.score import PlanComparison
from src.modules.fulfillment.domain.services.scheduling.engine.score import PlanScore
from src.modules.fulfillment.domain.services.scheduling.engine.score import compare_schedules
from src.modules.fulfillment.domain.services.scheduling.engine.score import score_schedule
from src.modules.fulfillment.domain.services.scheduling.engine.snapshot import EngineSnapshot
from src.modules.fulfillment.domain.services.scheduling.engine.snapshot import snapshot_from_json
from src.modules.fulfillment.domain.services.scheduling.engine.snapshot import snapshot_hash
from src.modules.fulfillment.domain.services.scheduling.engine.snapshot import snapshot_to_json
from src.modules.fulfillment.domain.services.scheduling.engine.validator import PlanViolation
from src.modules.fulfillment.domain.services.scheduling.engine.validator import ViolationRule
from src.modules.fulfillment.domain.services.scheduling.engine.validator import validate_schedule

__all__ = [
    "CONSTRUCTIVE_ENGINE",
    "CONSTRUCTIVE_ENGINE_VERSION",
    "EngineDeadlockError",
    "EngineError",
    "EngineRun",
    "EngineSnapshot",
    "EngineTimeBudgetError",
    "PeopleRecord",
    "PeopleScore",
    "PlanComparison",
    "PlanScore",
    "PlanViolation",
    "ViolationRule",
    "account_schedule",
    "compare_schedules",
    "has_people",
    "keeps_its_dates",
    "repair_schedule",
    "repair_schedule_with_people",
    "score_people",
    "score_schedule",
    "snapshot_from_json",
    "snapshot_hash",
    "snapshot_to_json",
    "validate_schedule",
]
