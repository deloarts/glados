"""
The reads of learned estimates. Every read loads the active samples and
learns from them on the spot (estimate_learning.py); while learning is off
they return the mode alone. A project's time against what was sold does not
depend on the mode.
"""

from collections.abc import Sequence
from itertools import groupby

from src.modules.catalogue.domain.entities.made_item_process import MadeItemProcess
from src.modules.catalogue.domain.errors import MadeItemNotFoundError
from src.modules.catalogue.domain.value_objects.step_role import StepRole
from src.modules.catalogue.ports.outbound.catalogue_queries import IMadeItemQueries
from src.modules.fulfillment.application.dto.learning_dto import ComplexityPairResult
from src.modules.fulfillment.application.dto.learning_dto import InspectionMinutesResult
from src.modules.fulfillment.application.dto.learning_dto import LearnedEstimateResult
from src.modules.fulfillment.application.dto.learning_dto import LearnedPositionEstimateResult
from src.modules.fulfillment.application.dto.learning_dto import LearnedProcessGroupEstimateResult
from src.modules.fulfillment.application.dto.learning_dto import LearningReportResult
from src.modules.fulfillment.application.dto.learning_dto import LotLearnedEstimatesResult
from src.modules.fulfillment.application.dto.learning_dto import MadeItemLearnedEstimatesResult
from src.modules.fulfillment.application.dto.learning_dto import OrderLearnedEstimateResult
from src.modules.fulfillment.application.dto.learning_dto import ProjectTimeAgainstSoldResult
from src.modules.fulfillment.application.dto.learning_dto import SourceAccuracyResult
from src.modules.fulfillment.domain.entities.admin_settings.planning import AdminPlanningSettings
from src.modules.fulfillment.domain.entities.learned_estimate_sample import SampleEstimates
from src.modules.fulfillment.domain.entities.learned_estimate_sample import method_key
from src.modules.fulfillment.domain.entities.lot_position import LotPosition
from src.modules.fulfillment.domain.errors import LotNotFoundError
from src.modules.fulfillment.domain.errors import ProductionOrderNotFoundError
from src.modules.fulfillment.domain.services.estimate_learning import EstimateLearner
from src.modules.fulfillment.domain.services.estimate_learning import LearningSettings
from src.modules.fulfillment.domain.services.estimate_learning import OrderToPredict
from src.modules.fulfillment.domain.services.estimate_learning import Prediction
from src.modules.fulfillment.domain.services.estimate_learning import learning_report
from src.modules.fulfillment.domain.services.learning_samples import ProcessEstimate
from src.modules.fulfillment.domain.services.learning_samples import sample_estimates
from src.modules.fulfillment.domain.services.learning_samples import step_estimates
from src.modules.fulfillment.domain.value_objects.learning import LearningMode
from src.modules.fulfillment.ports.outbound.fulfillment_settings_repository import (
    IFulfillmentSettingsRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.learned_estimate_sample_repository import (
    ILearnedEstimateSampleRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_lot_repository import (
    IProductionLotRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_order_repository import (
    IProductionOrderRepository,
)
from src.modules.workspace.domain.errors import ProjectNotFoundError
from src.modules.workspace.ports.outbound.workspace_queries import IProjectQueries
from src.shared_kernel.domain.services.clock import now_utc


def learning_settings(planning: AdminPlanningSettings) -> LearningSettings:
    return LearningSettings(
        anchor_weight=planning.learning_anchor_weight,
        half_life_days=planning.learning_half_life_days,
        revision_threshold=planning.learning_revision_threshold,
        min_samples=planning.learning_min_samples,
    )


# Learned values carry float noise from the weighted sums (20.249999 for
# 20.25), which a display rounding to one decimal turns the wrong way.
_MINUTES_DIGITS = 2
_RATIO_DIGITS = 4


def _rounded(value: float | None, digits: int) -> float | None:
    return round(value, digits) if value is not None else None


def to_result(p: Prediction) -> LearnedEstimateResult:
    return LearnedEstimateResult(
        source=p.source,
        level=p.level,
        factor=round(p.factor, _RATIO_DIGITS),
        samples=p.samples,
        estimate_minutes=_rounded(p.estimate_minutes, _MINUTES_DIGITS),
        learned_minutes=_rounded(p.learned_minutes, _MINUTES_DIGITS),
        spread=_rounded(p.spread, _RATIO_DIGITS),
    )


def _processes(processes: Sequence[MadeItemProcess]) -> dict[int, ProcessEstimate]:
    return {
        p.id: ProcessEstimate(
            setup_minutes=p.estimated_setup_minutes, minutes_per_piece=p.estimated_minutes_per_piece
        )
        for p in processes
    }


class _Learning:
    """Loads the planning settings and, while learning is on, a learner."""

    def __init__(
        self, samples: ILearnedEstimateSampleRepository, settings: IFulfillmentSettingsRepository
    ) -> None:
        self._samples = samples
        self._settings = settings

    async def load(self) -> tuple[LearningMode, EstimateLearner | None]:
        planning = await self._settings.get_planning()
        if planning.learning_mode == LearningMode.OFF:
            return planning.learning_mode, None
        learner = EstimateLearner(
            await self._samples.get_active(), learning_settings(planning), now_utc()
        )
        return planning.learning_mode, learner


def _position_order(
    position: LotPosition,
    part_number: str | None,
    revision: str,
    estimates: SampleEstimates,
    quantity: float,
) -> OrderToPredict:
    return OrderToPredict(
        method_keys=tuple(
            method_key(s.fabrication_method_id, s.inspection_method_id) for s in position.steps
        ),
        is_inspection=bool(position.steps)
        and all(s.role == StepRole.INSPECTION for s in position.steps),
        expected_complexity=position.expected_complexity,
        part_number=part_number,
        revision=revision,
        estimates=estimates,
        quantity=quantity,
    )


class GetLotLearnedEstimates:
    def __init__(
        self,
        samples: ILearnedEstimateSampleRepository,
        settings: IFulfillmentSettingsRepository,
        lots: IProductionLotRepository,
        made_items: IMadeItemQueries,
    ) -> None:
        self._learning = _Learning(samples, settings)
        self._lots = lots
        self._made_items = made_items

    async def execute(self, lot_id: int) -> LotLearnedEstimatesResult:
        lot = await self._lots.get_by_id(lot_id)
        if lot is None:
            raise LotNotFoundError(f"Production lot {lot_id} not found.")
        mode, learner = await self._learning.load()
        if learner is None:
            return LotLearnedEstimatesResult(mode=mode)
        item = await self._made_items.get_by_id(lot.made_item_id)
        processes = _processes(item.processes if item else [])
        positions = []
        for position in lot.positions:
            if not position.steps:
                continue
            order = _position_order(
                position,
                lot.made_item_part_number or None,
                lot.made_item_revision,
                step_estimates(position.steps, processes),
                position.quantity,
            )
            positions.append(
                LearnedPositionEstimateResult(
                    lot_position_id=position.id, estimate=to_result(learner.predict(order))
                )
            )
        return LotLearnedEstimatesResult(mode=mode, positions=positions)


class GetOrderLearnedEstimate:
    def __init__(
        self,
        samples: ILearnedEstimateSampleRepository,
        settings: IFulfillmentSettingsRepository,
        orders: IProductionOrderRepository,
        lots: IProductionLotRepository,
        made_items: IMadeItemQueries,
    ) -> None:
        self._learning = _Learning(samples, settings)
        self._orders = orders
        self._lots = lots
        self._made_items = made_items

    async def execute(self, order_id: int) -> OrderLearnedEstimateResult:
        order = await self._orders.get_by_id(order_id)
        if order is None:
            raise ProductionOrderNotFoundError(f"Production order {order_id} not found.")
        mode, learner = await self._learning.load()
        position = await self._lots.get_position_by_id(order.lot_position_id)
        if learner is None or position is None or not position.steps:
            return OrderLearnedEstimateResult(mode=mode)
        item = await self._made_items.get_by_id(order.made_item_id) if order.made_item_id else None
        processes = _processes(item.processes if item else [])
        prediction = learner.predict(
            _position_order(
                position,
                order.made_item_part_number or None,
                order.made_item_revision,
                sample_estimates(order, position.steps, processes),
                order.quantity,
            )
        )
        return OrderLearnedEstimateResult(mode=mode, estimate=to_result(prediction))


class GetMadeItemLearnedEstimates:
    """Per process group of a made item, the group a lot position takes,
    the learned value for one piece."""

    def __init__(
        self,
        samples: ILearnedEstimateSampleRepository,
        settings: IFulfillmentSettingsRepository,
        made_items: IMadeItemQueries,
    ) -> None:
        self._learning = _Learning(samples, settings)
        self._made_items = made_items

    async def execute(self, made_item_id: int) -> MadeItemLearnedEstimatesResult:
        item = await self._made_items.get_by_id(made_item_id)
        if item is None:
            raise MadeItemNotFoundError(f"Made item {made_item_id} not found.")
        mode, learner = await self._learning.load()
        if learner is None:
            return MadeItemLearnedEstimatesResult(mode=mode)
        ordered = sorted(item.processes, key=lambda p: (p.group_index, p.position))
        groups = []
        for group_index, members in groupby(ordered, key=lambda p: p.group_index):
            processes = list(members)
            pdm_known = all(p.estimated_minutes_per_piece is not None for p in processes)
            estimates = SampleEstimates(
                pdm_setup_minutes=float(sum(p.estimated_setup_minutes or 0 for p in processes))
                if pdm_known
                else None,
                pdm_minutes_per_piece=float(
                    sum(p.estimated_minutes_per_piece or 0.0 for p in processes)
                )
                if pdm_known
                else None,
            )
            order = OrderToPredict(
                method_keys=tuple(
                    method_key(p.fabrication_method_id, p.inspection_method_id) for p in processes
                ),
                is_inspection=all(p.role == StepRole.INSPECTION for p in processes),
                expected_complexity=None,
                part_number=item.part_number,
                revision=item.revision,
                estimates=estimates,
                quantity=1.0,
            )
            groups.append(
                LearnedProcessGroupEstimateResult(
                    group_index=group_index, estimate=to_result(learner.predict(order))
                )
            )
        return MadeItemLearnedEstimatesResult(mode=mode, groups=groups)


class GetLearningReport:
    def __init__(
        self, samples: ILearnedEstimateSampleRepository, settings: IFulfillmentSettingsRepository
    ) -> None:
        self._samples = samples
        self._settings = settings

    async def execute(self) -> LearningReportResult:
        planning = await self._settings.get_planning()
        if planning.learning_mode == LearningMode.OFF:
            return LearningReportResult(mode=planning.learning_mode, samples=0)
        samples = await self._samples.get_active()
        report = learning_report(samples)
        return LearningReportResult(
            mode=planning.learning_mode,
            samples=sum(1 for s in samples if s.learnable),
            sources=[
                SourceAccuracyResult(
                    source=s.source,
                    samples=s.samples,
                    factor=_rounded(s.factor, _RATIO_DIGITS),
                    median_ratio=_rounded(s.median_ratio, _RATIO_DIGITS),
                    spread=_rounded(s.spread, _RATIO_DIGITS),
                )
                for s in report.sources
            ],
            complexity=[
                ComplexityPairResult(expected=c.expected, assessed=c.assessed, count=c.count)
                for c in report.complexity
            ],
            inspection=[
                InspectionMinutesResult(
                    inspection_method_id=i.inspection_method_id,
                    samples=i.samples,
                    median_minutes_per_piece=_rounded(i.median_minutes_per_piece, _MINUTES_DIGITS),
                    median_setup_minutes=_rounded(i.median_setup_minutes, _MINUTES_DIGITS),
                )
                for i in report.inspection
            ],
        )


class GetProjectTimeAgainstSold:
    def __init__(
        self, samples: ILearnedEstimateSampleRepository, projects: IProjectQueries
    ) -> None:
        self._samples = samples
        self._projects = projects

    async def execute(self, project_id: int) -> ProjectTimeAgainstSoldResult:
        project = await self._projects.get_by_id(project_id)
        if project is None:
            raise ProjectNotFoundError(f"Project {project_id} not found.")
        samples = await self._samples.get_active_by_project_ids([project_id])
        return ProjectTimeAgainstSoldResult(
            project_id=project_id,
            production_minutes=round(
                sum(s.actual_total_minutes for s in samples if not s.is_inspection),
                _MINUTES_DIGITS,
            ),
            production_budget_minutes=project.production_time_budget,
            qa_minutes=round(
                sum(s.actual_total_minutes for s in samples if s.is_inspection), _MINUTES_DIGITS
            ),
            qa_budget_minutes=project.qa_time_budget,
            completed_orders=len(samples),
        )
