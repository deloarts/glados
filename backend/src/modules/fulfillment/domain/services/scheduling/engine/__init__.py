"""The constructive engine: dates a snapshot of the walk's inputs in one pass,
checks a schedule against the hard rules, scores it and compares two
schedules of one snapshot (repair.py, validator.py, score.py)."""

from src.modules.fulfillment.domain.services.scheduling.engine.repair import CONSTRUCTIVE_ENGINE
from src.modules.fulfillment.domain.services.scheduling.engine.repair import (
    CONSTRUCTIVE_ENGINE_VERSION,
)
from src.modules.fulfillment.domain.services.scheduling.engine.repair import EngineDeadlockError
from src.modules.fulfillment.domain.services.scheduling.engine.repair import EngineError
from src.modules.fulfillment.domain.services.scheduling.engine.repair import EngineTimeBudgetError
from src.modules.fulfillment.domain.services.scheduling.engine.repair import keeps_its_dates
from src.modules.fulfillment.domain.services.scheduling.engine.repair import repair_schedule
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
    "EngineSnapshot",
    "EngineTimeBudgetError",
    "PlanComparison",
    "PlanScore",
    "PlanViolation",
    "ViolationRule",
    "compare_schedules",
    "keeps_its_dates",
    "repair_schedule",
    "score_schedule",
    "snapshot_from_json",
    "snapshot_hash",
    "snapshot_to_json",
    "validate_schedule",
]
