"""What a recorded production plan is.

BASELINE is the nightly snapshot of the active scheduler's dates for the
committed horizon, the reference daily adherence is measured against.
SHADOW records a run of the constructive engine on the walk's inputs, set
beside the walk's own dates on the same inputs. Later kinds record drafts and
commitments. Stored as a plain string column.
"""

from enum import unique

from src.shared_kernel.domain.value_objects.value_enum import StrValueEnum


@unique
class PlanKind(StrValueEnum):
    """Kind of a ProductionPlan."""

    BASELINE = "baseline"
    SHADOW = "shadow"


@unique
class PlanStatus(StrValueEnum):
    """Where a ProductionPlan stands. A baseline is recorded once and never
    changes afterwards."""

    RECORDED = "recorded"


@unique
class SchedulerMode(StrValueEnum):
    """Which scheduler dates the orders, and which one dated a recorded plan.
    CURRENT is the forward walk with Auto-Plan. SHADOW keeps the walk and
    also runs the constructive engine beside it, nightly and after each
    Auto-Plan run, without writing its dates. EXPERIMENTAL lets the engine
    date the orders; it is not offered yet."""

    CURRENT = "current"
    SHADOW = "shadow"
    EXPERIMENTAL = "experimental"
