"""What a recorded production plan is.

BASELINE is the nightly snapshot of the scheduler's dates for the committed
horizon, the reference daily adherence is measured against. Later kinds
record drafts and commitments. Stored as a plain string column.
"""

from enum import unique

from src.shared_kernel.domain.value_objects.value_enum import StrValueEnum


@unique
class PlanKind(StrValueEnum):
    """Kind of a ProductionPlan."""

    BASELINE = "baseline"
    # TODO: no plan of this kind is recorded since the shadow run was
    # removed; it stays so that old rows still read. Drop it together with
    # those rows.
    SHADOW = "shadow"


@unique
class PlanStatus(StrValueEnum):
    """Where a ProductionPlan stands. A baseline is recorded once and never
    changes afterwards."""

    RECORDED = "recorded"
