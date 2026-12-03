"""The value objects of learned estimates.

An estimate source names where an order's estimate came from: the PDM
estimate of the made item's process, the Glados estimate (a lot step a
planner changed away from PDM), the share of the project's sold time
budget, the duration a planner typed for the order, or none at all, when
only the actual minutes count. A sample source says how the actual time of
an order was measured. An exclusion marks a sample that is kept but never
learned from.
"""

from enum import unique

from src.shared_kernel.domain.value_objects.value_enum import StrValueEnum


@unique
class EstimateSource(StrValueEnum):
    PDM = "pdm"
    GLADOS = "glados"
    BUDGET = "budget"
    PLANNER = "planner"
    NONE = "none"


@unique
class SampleSource(StrValueEnum):
    """The operator's assessment, or the booked work time when the order
    has none."""

    ASSESSMENT = "assessment"
    INTERVALS = "intervals"


@unique
class SampleExclusion(StrValueEnum):
    """Why a sample is not learned from: the order was cut back to the
    pieces it had processed, or it has no pieces or no minutes."""

    CUT = "cut"
    NO_PIECES = "no_pieces"
    NO_TIME = "no_time"


@unique
class LearningMode(StrValueEnum):
    """Whether learned estimates are shown. Samples are recorded in every
    mode, so learning has a history once it is switched on."""

    OFF = "off"
    SHOW_ONLY = "show_only"


@unique
class LearningLevel(StrValueEnum):
    """Where a learned value comes from, finest first: the item's own
    history, its method tuple and expected complexity, the tuple alone, any
    of its methods, the whole shop, or nothing learned yet."""

    ITEM = "item"
    KEY = "key"
    METHODS = "methods"
    METHOD = "method"
    SHOP = "shop"
    ANCHOR = "anchor"
