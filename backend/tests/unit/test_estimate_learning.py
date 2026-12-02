"""
Learned estimates (domain/services/estimate_learning.py): the correction per
estimate source as a ratio of sums, the fallback from the finest key to the
shop, the half-life, a repeat item fading towards its own history, a moved
revision, the pick of the most reliable source, the KPI report and the
rounding of the results.
"""

from dataclasses import replace
from datetime import UTC
from datetime import datetime
from datetime import timedelta

import pytest

from src.modules.fulfillment.application.use_cases.learning.learned_estimates import to_result
from src.modules.fulfillment.domain.entities.learned_estimate_sample import LearnedEstimateSample
from src.modules.fulfillment.domain.entities.learned_estimate_sample import SampleEstimates
from src.modules.fulfillment.domain.services.estimate_learning import EstimateLearner
from src.modules.fulfillment.domain.services.estimate_learning import LearningSettings
from src.modules.fulfillment.domain.services.estimate_learning import OrderToPredict
from src.modules.fulfillment.domain.services.estimate_learning import Prediction
from src.modules.fulfillment.domain.services.estimate_learning import learning_report
from src.modules.fulfillment.domain.value_objects.learning import EstimateSource
from src.modules.fulfillment.domain.value_objects.learning import LearningLevel
from src.modules.fulfillment.domain.value_objects.learning import SampleExclusion
from src.modules.fulfillment.domain.value_objects.learning import SampleSource
from src.modules.fulfillment.domain.value_objects.production_status import ComplexityClass

NOW = datetime(2026, 12, 1, tzinfo=UTC)
SETTINGS = LearningSettings(
    anchor_weight=2, half_life_days=182, revision_threshold=25, min_samples=2
)
PDM = SampleEstimates(pdm_setup_minutes=0.0, pdm_minutes_per_piece=1.0)


def _sample(
    actual: float,
    *,
    keys: tuple[str, ...] = ("f1",),
    complexity: ComplexityClass | None = ComplexityClass.NORMAL,
    part: str | None = None,
    revision: str = "A",
    estimates: SampleEstimates = PDM,
    age_days: int = 0,
    inspection: bool = False,
) -> LearnedEstimateSample:
    return LearnedEstimateSample(
        id=0,
        production_order_id=None,
        production_order_number="PO",
        project_id=1,
        made_item_id=None,
        part_number=part,
        revision=revision,
        method_keys=keys,
        is_inspection=inspection,
        expected_complexity=complexity,
        assessed_complexity=None,
        source=SampleSource.ASSESSMENT,
        actual_setup_minutes=None,
        actual_attended_minutes=None,
        actual_unattended_minutes=None,
        actual_total_minutes=actual,
        pieces=10.0,
        quantity=10.0,
        estimates=estimates,
        completed_at=NOW - timedelta(days=age_days),
        created=NOW,
    )


def _order(**values: object) -> OrderToPredict:
    order = OrderToPredict(
        method_keys=("f1",),
        is_inspection=False,
        expected_complexity=ComplexityClass.NORMAL,
        part_number=None,
        revision="A",
        estimates=PDM,
        quantity=10.0,
    )
    return replace(order, **values)  # type: ignore[arg-type]


def _learn(
    *samples: LearnedEstimateSample, settings: LearningSettings = SETTINGS
) -> EstimateLearner:
    return EstimateLearner(samples, settings, NOW)


def test_the_factor_is_a_ratio_of_sums_on_the_finest_key() -> None:
    learner = _learn(_sample(10.0), _sample(30.0))

    prediction = learner.predict(_order())

    assert prediction.source == EstimateSource.PDM
    assert prediction.level == LearningLevel.KEY
    # (10 + 30) / (10 + 10) estimated minutes.
    assert prediction.factor == pytest.approx(2.0)
    assert prediction.estimate_minutes == pytest.approx(10.0)
    assert prediction.learned_minutes == pytest.approx(20.0)
    assert prediction.samples == 2


def test_too_few_samples_fall_back_level_by_level() -> None:
    other_complexity = (_sample(20.0, complexity=ComplexityClass.VERY),) * 2
    other_tuple = (_sample(30.0, keys=("f1", "f2")),) * 2
    other_method = (_sample(40.0, keys=("f3",)),) * 2

    assert _learn(*other_complexity).predict(_order()).level == LearningLevel.METHODS
    assert _learn(*other_tuple).predict(_order()).level == LearningLevel.METHOD
    shop = _learn(*other_method).predict(_order())
    assert shop.level == LearningLevel.SHOP
    assert shop.factor == pytest.approx(4.0)


def test_with_too_few_samples_anywhere_nothing_is_learned() -> None:
    prediction = _learn(_sample(20.0)).predict(_order())

    assert prediction.level == LearningLevel.ANCHOR
    assert prediction.learned_minutes is None
    assert prediction.estimate_minutes == pytest.approx(10.0)


def test_an_older_sample_weighs_half_after_one_half_life() -> None:
    learner = _learn(_sample(10.0), _sample(40.0, age_days=182))

    # (10 * 1 + 40 * 0.5) / (10 * 1 + 10 * 0.5)
    assert learner.predict(_order()).factor == pytest.approx(2.0)


def test_a_repeat_item_fades_from_the_calibration_to_its_own_history() -> None:
    calibration = (_sample(10.0), _sample(10.0))
    own = _sample(30.0, part="P-1")
    learner = _learn(*calibration, own)

    prediction = learner.predict(_order(part_number="P-1"))

    # Calibration over all three samples is 50 / 30; the item's own factor
    # is 3, weighted 1 against the anchor weight 2.
    calibrated = 50.0 / 30.0
    assert prediction.level == LearningLevel.ITEM
    assert prediction.factor == pytest.approx((1 * 3.0 + 2 * calibrated) / 3)


def test_without_a_calibration_a_repeat_item_fades_from_the_estimate_itself() -> None:
    learner = _learn(_sample(30.0, part="P-1"), settings=replace(SETTINGS, min_samples=3))

    prediction = learner.predict(_order(part_number="P-1"))

    # Its own factor 3 weighted 1 against the estimate's factor 1 weighted 2.
    assert prediction.level == LearningLevel.ITEM
    assert prediction.factor == pytest.approx((1 * 3.0 + 2 * 1.0) / 3)


def test_minutes_per_piece_of_its_own_need_the_minimum_samples() -> None:
    none = SampleEstimates()
    one = _learn(_sample(30.0, part="P-1", estimates=none))
    two = _learn(*(_sample(30.0, part="P-1", estimates=none),) * 2)

    order = _order(part_number="P-1", estimates=none)

    # One sample is below the minimum of two, and no estimate can stand in.
    assert one.predict(order).level == LearningLevel.ANCHOR
    assert two.predict(order).level == LearningLevel.ITEM
    assert two.predict(order).factor == pytest.approx(3.0)


def test_a_repeat_item_learns_only_from_its_orders_of_the_same_kind() -> None:
    inspection = _sample(30.0, part="P-1", keys=("i1",), inspection=True)
    other_methods = _sample(30.0, part="P-1", keys=("f1", "f2"))
    learner = _learn(inspection, other_methods)

    prediction = learner.predict(_order(part_number="P-1"))

    assert prediction.level == LearningLevel.ANCHOR
    assert prediction.learned_minutes is None


def test_a_revision_whose_pdm_estimate_moved_counts_a_quarter() -> None:
    old = SampleEstimates(pdm_setup_minutes=0.0, pdm_minutes_per_piece=2.0)
    learner = _learn(
        _sample(10.0, part="P-1", revision="B"),
        _sample(80.0, part="P-1", revision="A", estimates=old),
        settings=replace(SETTINGS, min_samples=10, anchor_weight=0),
    )

    prediction = learner.predict(_order(part_number="P-1", revision="B"))

    # Revision A had 2 min per piece, now 1: it counts 0.25.
    assert prediction.factor == pytest.approx((10 + 80 * 0.25) / (10 + 20 * 0.25))


def test_the_source_with_the_smaller_spread_wins() -> None:
    both = SampleEstimates(pdm_minutes_per_piece=1.0, planner_minutes=20.0)
    learner = _learn(
        _sample(10.0, estimates=both), _sample(30.0, estimates=both), _sample(20.0, estimates=both)
    )

    prediction = learner.predict(_order(estimates=both))

    # PDM ratios 1, 3, 2 spread widely; the planner's 0.5, 1.5, 1 the same
    # relative to their factor, so the priority decides: PDM first.
    assert prediction.source == EstimateSource.PDM
    steady = SampleEstimates(pdm_minutes_per_piece=1.0, planner_minutes=1.0)
    learner = _learn(
        _sample(10.0, estimates=replace(steady, planner_minutes=10.0)),
        _sample(30.0, estimates=replace(steady, planner_minutes=30.0)),
    )
    assert learner.predict(_order(estimates=steady)).source == EstimateSource.PLANNER


def test_inspection_orders_learn_only_from_inspection_orders() -> None:
    learner = _learn(_sample(20.0), _sample(20.0))

    prediction = learner.predict(_order(is_inspection=True))

    assert prediction.level == LearningLevel.ANCHOR


def test_without_any_estimate_plain_minutes_per_piece_are_learned() -> None:
    none = SampleEstimates()
    learner = _learn(_sample(20.0, estimates=none), _sample(40.0, estimates=none))

    prediction = learner.predict(_order(estimates=none))

    assert prediction.source == EstimateSource.NONE
    assert prediction.factor == pytest.approx(3.0)
    assert prediction.estimate_minutes is None
    assert prediction.learned_minutes == pytest.approx(30.0)


def test_excluded_samples_are_not_learned_from() -> None:
    excluded = replace(_sample(90.0), exclusion=SampleExclusion.CUT)

    assert _learn(_sample(10.0), excluded).predict(_order()).level == LearningLevel.ANCHOR


def test_the_report_rates_each_source_counts_complexity_pairs_and_inspection_minutes() -> None:
    assessed = replace(_sample(20.0), assessed_complexity=ComplexityClass.VERY)
    inspection = replace(_sample(15.0, keys=("i4",), inspection=True), actual_setup_minutes=5.0)

    report = learning_report([_sample(10.0), assessed, inspection])

    pdm = next(s for s in report.sources if s.source == EstimateSource.PDM)
    assert pdm.samples == 2
    assert pdm.factor == pytest.approx(1.5)
    assert [(c.expected, c.assessed, c.count) for c in report.complexity] == [
        (ComplexityClass.NORMAL, ComplexityClass.VERY, 1)
    ]
    assert report.inspection[0].inspection_method_id == 4
    assert report.inspection[0].median_minutes_per_piece == pytest.approx(1.0)
    assert report.inspection[0].median_setup_minutes == pytest.approx(5.0)


def test_a_result_drops_the_float_noise_of_the_sums() -> None:
    prediction = Prediction(
        source=EstimateSource.GLADOS,
        level=LearningLevel.ITEM,
        factor=1.3499999999999999,
        samples=1,
        estimate_minutes=15.0,
        learned_minutes=20.249999999999996,
        spread=None,
    )

    result = to_result(prediction)

    # Unrounded, 20.249999 would show as 20.2 minutes instead of 20.3.
    assert result.factor == 1.35
    assert result.learned_minutes == 20.25
