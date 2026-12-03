"""
Learned estimates, computed from the samples on read. No I/O.

For each estimate source a correction factor is learned: the ratio of the
summed actual minutes to the summed estimated minutes, each sample weighted
by its age (it loses half its weight every half-life). The source NONE has
no estimate and counts pieces instead, so its factor is plain minutes per
piece.

A factor is looked up from the finest level with enough samples: the
order's method tuple with its expected complexity, the tuple alone, any of
its methods, the whole shop. Inspection orders learn only from inspection
orders and fabrication orders only from fabrication orders. With too few
samples on every level nothing is learned and the estimate stays as it is.

A repeat item, one whose part number has samples of its own with the same
methods and of the same kind, fades from that calibrated factor to its own
history: with n weighted samples of its own and the anchor weight k, its
factor is (n * own + k * calibrated) / (n + k). Where no level is
calibrated yet, the estimate itself stands in with the factor 1, so a
single order of its own moves the estimate only part of the way. The
source NONE has no estimate to stand in; it uses its own history alone,
and only once that has the minimum number of samples. Samples of another
revision whose PDM estimate moved by more than the revision threshold
count a quarter.

For an order, every source it has an estimate for is learned, and the one
with the smallest spread wins; the prediction names it.
"""

from collections.abc import Callable
from collections.abc import Iterable
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from math import inf
from math import sqrt
from statistics import median

from src.modules.fulfillment.domain.entities.learned_estimate_sample import LearnedEstimateSample
from src.modules.fulfillment.domain.entities.learned_estimate_sample import SampleEstimates
from src.modules.fulfillment.domain.value_objects.learning import EstimateSource
from src.modules.fulfillment.domain.value_objects.learning import LearningLevel
from src.modules.fulfillment.domain.value_objects.production_status import ComplexityClass
from src.shared_kernel.domain.services.clock import as_utc

# The order sources are preferred in when their spread is the same.
SOURCE_PRIORITY = (
    EstimateSource.PDM,
    EstimateSource.GLADOS,
    EstimateSource.PLANNER,
    EstimateSource.BUDGET,
    EstimateSource.NONE,
)
# The weight of another revision's sample whose PDM estimate moved beyond
# the revision threshold.
_MOVED_REVISION_WEIGHT = 0.25
_SECONDS_PER_DAY = 86400


@dataclass(frozen=True)
class LearningSettings:
    anchor_weight: int
    half_life_days: int
    # Percent.
    revision_threshold: float
    min_samples: int


@dataclass(frozen=True)
class OrderToPredict:
    method_keys: tuple[str, ...]
    is_inspection: bool
    expected_complexity: ComplexityClass | None
    part_number: str | None
    revision: str
    estimates: SampleEstimates
    quantity: float


@dataclass(frozen=True)
class Prediction:
    source: EstimateSource
    level: LearningLevel
    # Actual over estimate; minutes per piece for the source NONE.
    factor: float
    samples: int
    # The source's own estimate for the quantity, and the learned one; None
    # where nothing is learned yet.
    estimate_minutes: float | None
    learned_minutes: float | None
    # Relative spread of the samples' ratios around the factor.
    spread: float | None


@dataclass(frozen=True)
class _Fit:
    factor: float
    count: int
    weight: float
    spread: float | None


def _age_weight(sample: LearnedEstimateSample, now: datetime, half_life_days: int) -> float:
    days = max((as_utc(now) - as_utc(sample.completed_at)).total_seconds() / _SECONDS_PER_DAY, 0.0)
    return float(0.5 ** (days / max(half_life_days, 1)))


def _fit(pairs: Sequence[tuple[float, float, float]]) -> _Fit | None:
    """The ratio of sums over (actual, estimate, weight) triples."""
    usable = [(a, e, w) for a, e, w in pairs if e > 0 and w > 0]
    if not usable:
        return None
    weight = sum(w for _a, _e, w in usable)
    estimate = sum(e * w for _a, e, w in usable)
    factor = sum(a * w for a, _e, w in usable) / estimate
    spread = None
    if len(usable) > 1 and factor > 0:
        variance = sum(w * (a / e - factor) ** 2 for a, e, w in usable) / weight
        spread = sqrt(variance) / factor
    return _Fit(factor=factor, count=len(usable), weight=weight, spread=spread)


class EstimateLearner:
    def __init__(
        self, samples: Iterable[LearnedEstimateSample], settings: LearningSettings, now: datetime
    ) -> None:
        self._samples = [s for s in samples if s.learnable]
        self._settings = settings
        self._now = now

    def predict(self, order: OrderToPredict) -> Prediction:
        predictions = [self._predict(order, source) for source in order.estimates.sources()]
        learned = [p for p in predictions if p.level != LearningLevel.ANCHOR]
        if learned:
            return min(
                learned,
                key=lambda p: (
                    p.spread if p.spread is not None else inf,
                    SOURCE_PRIORITY.index(p.source),
                ),
            )
        return min(predictions, key=lambda p: SOURCE_PRIORITY.index(p.source))

    def _predict(self, order: OrderToPredict, source: EstimateSource) -> Prediction:
        estimate = order.estimates.total(source, order.quantity, order.quantity)
        level, fit = self._calibration(order, source)
        own = self._own_history(order, source)
        factor = self._item_factor(own, fit, source) if own is not None else None
        if own is not None and factor is not None:
            return self._prediction(source, LearningLevel.ITEM, factor, own, estimate)
        if fit is None:
            return Prediction(
                source=source,
                level=LearningLevel.ANCHOR,
                factor=1.0,
                samples=0,
                estimate_minutes=None if source == EstimateSource.NONE else estimate,
                learned_minutes=None,
                spread=None,
            )
        return self._prediction(source, level, fit.factor, fit, estimate)

    def _item_factor(self, own: _Fit, fit: _Fit | None, source: EstimateSource) -> float | None:
        """The repeat item's factor, faded from the calibrated one, or from
        the estimate itself where nothing is calibrated; None where neither
        exists and its own history is too short to stand alone."""
        if fit is not None:
            anchor = fit.factor
        elif source != EstimateSource.NONE:
            anchor = 1.0
        elif own.count >= self._settings.min_samples:
            return own.factor
        else:
            return None
        k = self._settings.anchor_weight
        return (own.weight * own.factor + k * anchor) / (own.weight + k)

    @staticmethod
    def _prediction(
        source: EstimateSource,
        level: LearningLevel,
        factor: float,
        fit: _Fit,
        estimate: float | None,
    ) -> Prediction:
        return Prediction(
            source=source,
            level=level,
            factor=factor,
            samples=fit.count,
            estimate_minutes=None if source == EstimateSource.NONE else estimate,
            learned_minutes=factor * estimate if estimate is not None else None,
            spread=fit.spread,
        )

    def _calibration(
        self, order: OrderToPredict, source: EstimateSource
    ) -> tuple[LearningLevel, _Fit | None]:
        keys = set(order.method_keys)
        levels: list[tuple[LearningLevel, Callable[[LearnedEstimateSample], bool]]] = []
        if order.expected_complexity is not None:
            levels.append(
                (
                    LearningLevel.KEY,
                    lambda s: (
                        s.method_keys == order.method_keys
                        and s.expected_complexity == order.expected_complexity
                    ),
                )
            )
        levels += [
            (LearningLevel.METHODS, lambda s: s.method_keys == order.method_keys),
            (LearningLevel.METHOD, lambda s: bool(keys & set(s.method_keys))),
            (LearningLevel.SHOP, lambda _s: True),
        ]
        pool = [s for s in self._samples if s.is_inspection == order.is_inspection]
        for level, matches in levels:
            fit = _fit(self._pairs((s for s in pool if matches(s)), source))
            if fit is not None and fit.count >= self._settings.min_samples:
                return level, fit
        return LearningLevel.ANCHOR, None

    def _own_history(self, order: OrderToPredict, source: EstimateSource) -> _Fit | None:
        if order.part_number is None:
            return None
        # Only orders like this one: an inspection of the part says nothing
        # about its fabrication, nor one method sequence about another.
        own = [
            s
            for s in self._samples
            if s.part_number == order.part_number
            and s.is_inspection == order.is_inspection
            and s.method_keys == order.method_keys
        ]
        return _fit(self._pairs(own, source, order))

    def _pairs(
        self,
        samples: Iterable[LearnedEstimateSample],
        source: EstimateSource,
        order: OrderToPredict | None = None,
    ) -> list[tuple[float, float, float]]:
        pairs = []
        for sample in samples:
            estimate = sample.estimates.total(source, sample.pieces, sample.quantity)
            if estimate is None:
                continue
            weight = _age_weight(sample, self._now, self._settings.half_life_days)
            if order is not None and self._revision_moved(sample, order):
                weight *= _MOVED_REVISION_WEIGHT
            pairs.append((sample.actual_total_minutes, estimate, weight))
        return pairs

    def _revision_moved(self, sample: LearnedEstimateSample, order: OrderToPredict) -> bool:
        if sample.revision == order.revision:
            return False
        before = sample.estimates.pdm_minutes_per_piece
        now = order.estimates.pdm_minutes_per_piece
        if before is None or now is None or before <= 0:
            return False
        return abs(now - before) / before * 100 > self._settings.revision_threshold


# ── The KPI report ──────────────────────────────────────────────────────


@dataclass(frozen=True)
class SourceAccuracy:
    source: EstimateSource
    samples: int
    # Summed actual over summed estimate, and the median of the ratios.
    factor: float | None
    median_ratio: float | None
    spread: float | None


@dataclass(frozen=True)
class ComplexityPair:
    expected: ComplexityClass
    assessed: ComplexityClass
    count: int


@dataclass(frozen=True)
class InspectionMinutes:
    inspection_method_id: int
    samples: int
    median_minutes_per_piece: float | None
    median_setup_minutes: float | None


@dataclass(frozen=True)
class LearningReport:
    sources: list[SourceAccuracy]
    complexity: list[ComplexityPair]
    inspection: list[InspectionMinutes]


def learning_report(samples: Iterable[LearnedEstimateSample]) -> LearningReport:
    usable = [s for s in samples if s.learnable]
    fabrication = [s for s in usable if not s.is_inspection]
    return LearningReport(
        sources=[_source_accuracy(fabrication, source) for source in SOURCE_PRIORITY],
        complexity=_complexity_pairs(usable),
        inspection=_inspection_minutes([s for s in usable if s.is_inspection]),
    )


def _source_accuracy(
    samples: Sequence[LearnedEstimateSample], source: EstimateSource
) -> SourceAccuracy:
    pairs = [
        (s.actual_total_minutes, estimate, 1.0)
        for s in samples
        if (estimate := s.estimates.total(source, s.pieces, s.quantity)) is not None
    ]
    fit = _fit(pairs)
    ratios = [a / e for a, e, _w in pairs if e > 0]
    return SourceAccuracy(
        source=source,
        samples=fit.count if fit else 0,
        factor=fit.factor if fit else None,
        median_ratio=median(ratios) if ratios else None,
        spread=fit.spread if fit else None,
    )


def _complexity_pairs(samples: Sequence[LearnedEstimateSample]) -> list[ComplexityPair]:
    counts: dict[tuple[ComplexityClass, ComplexityClass], int] = {}
    for s in samples:
        if s.expected_complexity is not None and s.assessed_complexity is not None:
            key = (s.expected_complexity, s.assessed_complexity)
            counts[key] = counts.get(key, 0) + 1
    order = list(ComplexityClass)
    return [
        ComplexityPair(expected=e, assessed=a, count=n)
        for (e, a), n in sorted(
            counts.items(), key=lambda i: (order.index(i[0][0]), order.index(i[0][1]))
        )
    ]


def _inspection_minutes(samples: Sequence[LearnedEstimateSample]) -> list[InspectionMinutes]:
    per_piece: dict[int, list[float]] = {}
    setup: dict[int, list[float]] = {}
    for s in samples:
        processing = s.actual_total_minutes - (s.actual_setup_minutes or 0.0)
        for key in set(s.method_keys):
            if not key.startswith("i"):
                continue
            method_id = int(key[1:])
            per_piece.setdefault(method_id, []).append(processing / s.pieces)
            if s.actual_setup_minutes is not None:
                setup.setdefault(method_id, []).append(s.actual_setup_minutes)
    return [
        InspectionMinutes(
            inspection_method_id=method_id,
            samples=len(values),
            median_minutes_per_piece=median(values),
            median_setup_minutes=median(setup[method_id]) if setup.get(method_id) else None,
        )
        for method_id, values in sorted(per_piece.items())
    ]
