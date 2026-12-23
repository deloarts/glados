"""Domain entity for the planning settings singleton: how far ahead the
committed horizon reaches and when a commitment counts as stale, how long
recorded plans are kept, from when the booking quality view counts bookings,
and how the lot promise measures and reports its buffer status."""

from dataclasses import dataclass
from datetime import datetime
from datetime import time

from src.modules.fulfillment.domain.value_objects.learning import LearningMode
from src.modules.fulfillment.domain.value_objects.release_mode import ReleaseMode
from src.shared_kernel.domain.entities.base import Entity

# The committed horizon in working days. A week is the default; more than a
# month would commit work nobody can foresee.
DEFAULT_COMMIT_HORIZON_WORKING_DAYS = 5
MAX_COMMIT_HORIZON_WORKING_DAYS = 20

# A resource's commitment is stale once its newest commit is this many
# working days old, so a planner sees that the committed week is running out.
DEFAULT_COMMIT_STALE_WORKING_DAYS = 2
MAX_COMMIT_STALE_WORKING_DAYS = 20

# The floor starts an order in sequence when it is among the first this many
# of its machine's dispatch list.
DEFAULT_DISPATCH_TOLERANCE = 3
MAX_DISPATCH_TOLERANCE = 20

# How long recorded plans, the nightly baseline among them, are kept. A
# year and a bit keeps one full year of daily adherence comparable.
DEFAULT_PLAN_RETENTION_DAYS = 400
MIN_PLAN_RETENTION_DAYS = 30
MAX_PLAN_RETENTION_DAYS = 3650

# The working days a GREEN promise leaves before its target date.
DEFAULT_BUFFER_MARGIN_WORKING_DAYS = 2
MAX_BUFFER_MARGIN_WORKING_DAYS = 20

# How long a new promise colour must hold before it counts, so a status
# that flips back and forth within a shift raises no signal.
DEFAULT_PROMISE_HYSTERESIS_MINUTES = 120
MAX_PROMISE_HYSTERESIS_MINUTES = 24 * 60

# The days raw material without a date is assumed to take to arrive.
DEFAULT_MATERIAL_LEAD_DAYS = 10
MAX_MATERIAL_LEAD_DAYS = 365

# When the morning digest of the promises goes out, local to the tenant.
DEFAULT_DIGEST_TIME = time(6, 0)

# Learned estimates. The anchor weight counts the calibrated estimate of a
# repeat item like this many orders of its own history; a sample loses half
# its weight every half-life; another revision's history counts less once
# its PDM estimate moved by more than the threshold, in percent; and a level
# of the fallback stands on its own from the minimum number of samples.
DEFAULT_LEARNING_ANCHOR_WEIGHT = 2
MAX_LEARNING_ANCHOR_WEIGHT = 50
DEFAULT_LEARNING_HALF_LIFE_DAYS = 182
MIN_LEARNING_HALF_LIFE_DAYS = 7
MAX_LEARNING_HALF_LIFE_DAYS = 3650
DEFAULT_LEARNING_REVISION_THRESHOLD = 25.0
DEFAULT_LEARNING_MIN_SAMPLES = 3
MAX_LEARNING_MIN_SAMPLES = 100

# The seconds one run of the constructive engine may take before it gives up.
# The last persisted dates stay then and the schedule is marked stale. A full
# dating of a busy shop takes well under one second.
DEFAULT_ENGINE_TIME_BUDGET_SECONDS = 10
MIN_ENGINE_TIME_BUDGET_SECONDS = 1
MAX_ENGINE_TIME_BUDGET_SECONDS = 120


@dataclass
class AdminPlanningSettings(Entity):
    """Settings of the planning features that work next to the scheduler:
    the nightly baseline, its retention and the booking quality view."""

    # Working days from today the baseline records and a planner commits.
    commit_horizon_working_days: int
    # Recorded plans whose plan day is older than this many days are purged.
    plan_retention_days: int
    # The booking quality view counts bookings from this moment on, so
    # pauses booked before a cause could be picked are not counted as
    # missing one.
    booking_quality_since: datetime
    buffer_margin_working_days: int = DEFAULT_BUFFER_MARGIN_WORKING_DAYS
    promise_hysteresis_minutes: int = DEFAULT_PROMISE_HYSTERESIS_MINUTES
    default_material_lead_days: int = DEFAULT_MATERIAL_LEAD_DAYS
    # The digest exists in the app every morning; with this on it is also
    # mailed, while mail is enabled globally.
    digest_mail_enabled: bool = False
    digest_time: time = DEFAULT_DIGEST_TIME
    # Whether learned estimates are shown; samples are recorded either way.
    learning_mode: LearningMode = LearningMode.SHOW_ONLY
    learning_anchor_weight: int = DEFAULT_LEARNING_ANCHOR_WEIGHT
    learning_half_life_days: int = DEFAULT_LEARNING_HALF_LIFE_DAYS
    learning_revision_threshold: float = DEFAULT_LEARNING_REVISION_THRESHOLD
    learning_min_samples: int = DEFAULT_LEARNING_MIN_SAMPLES
    engine_time_budget_seconds: int = DEFAULT_ENGINE_TIME_BUDGET_SECONDS
    # Whether the engine draws the people's minutes when it dates the orders.
    plan_with_people: bool = True
    commit_stale_working_days: int = DEFAULT_COMMIT_STALE_WORKING_DAYS
    dispatch_tolerance: int = DEFAULT_DISPATCH_TOLERANCE
    # How lots are released to the floor (lot_release.py).
    release_mode: ReleaseMode = ReleaseMode.AUTOMATIC
