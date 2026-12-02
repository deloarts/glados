"""
SQLAlchemy implementation of ILearnedEstimateSampleRepository.
"""

from datetime import datetime

from sqlalchemy import and_
from sqlalchemy import or_
from sqlalchemy import select
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.fulfillment.adapters.outbound.persistence.models.learned_estimate_sample_model import (
    LearnedEstimateSampleOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.manufacturing_assessment_model import (
    ManufacturingAssessmentOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.production_order_model import (
    ProductionOrderOrmModel,
)
from src.modules.fulfillment.domain.entities.learned_estimate_sample import LearnedEstimateSample
from src.modules.fulfillment.domain.entities.learned_estimate_sample import SampleEstimates
from src.modules.fulfillment.domain.value_objects.learning import SampleExclusion
from src.modules.fulfillment.domain.value_objects.learning import SampleSource
from src.modules.fulfillment.domain.value_objects.production_status import ComplexityClass
from src.modules.fulfillment.domain.value_objects.production_status import ProductionOrderStatus

_Model = LearnedEstimateSampleOrmModel


def _to_entity(o: _Model) -> LearnedEstimateSample:
    return LearnedEstimateSample(
        id=o.id,
        public_id=o.public_id,
        production_order_id=o.production_order_id,
        production_order_number=o.production_order_number,
        project_id=o.project_id,
        made_item_id=o.made_item_id,
        part_number=o.part_number,
        revision=o.revision,
        method_keys=tuple(o.method_keys),
        is_inspection=o.is_inspection,
        expected_complexity=ComplexityClass(o.expected_complexity)
        if o.expected_complexity
        else None,
        assessed_complexity=ComplexityClass(o.assessed_complexity)
        if o.assessed_complexity
        else None,
        source=SampleSource(o.source),
        actual_setup_minutes=o.actual_setup_minutes,
        actual_attended_minutes=o.actual_attended_minutes,
        actual_unattended_minutes=o.actual_unattended_minutes,
        actual_total_minutes=o.actual_total_minutes,
        pieces=o.pieces,
        quantity=o.quantity,
        estimates=SampleEstimates(
            pdm_setup_minutes=o.pdm_setup_minutes,
            pdm_minutes_per_piece=o.pdm_minutes_per_piece,
            glados_setup_minutes=o.glados_setup_minutes,
            glados_minutes_per_piece=o.glados_minutes_per_piece,
            budget_minutes_per_piece=o.budget_minutes_per_piece,
            planner_minutes=o.planner_minutes,
        ),
        completed_at=o.completed_at,
        created=o.created,
        superseded_at=o.superseded_at,
        exclusion=SampleExclusion(o.exclusion) if o.exclusion else None,
    )


def _to_model(s: LearnedEstimateSample) -> _Model:
    e = s.estimates
    return _Model(
        public_id=s.public_id,
        production_order_id=s.production_order_id,
        production_order_number=s.production_order_number,
        project_id=s.project_id,
        made_item_id=s.made_item_id,
        part_number=s.part_number,
        revision=s.revision,
        method_keys=list(s.method_keys),
        is_inspection=s.is_inspection,
        expected_complexity=s.expected_complexity.value if s.expected_complexity else None,
        assessed_complexity=s.assessed_complexity.value if s.assessed_complexity else None,
        source=s.source.value,
        actual_setup_minutes=s.actual_setup_minutes,
        actual_attended_minutes=s.actual_attended_minutes,
        actual_unattended_minutes=s.actual_unattended_minutes,
        actual_total_minutes=s.actual_total_minutes,
        pieces=s.pieces,
        quantity=s.quantity,
        pdm_setup_minutes=e.pdm_setup_minutes,
        pdm_minutes_per_piece=e.pdm_minutes_per_piece,
        glados_setup_minutes=e.glados_setup_minutes,
        glados_minutes_per_piece=e.glados_minutes_per_piece,
        budget_minutes_per_piece=e.budget_minutes_per_piece,
        planner_minutes=e.planner_minutes,
        completed_at=s.completed_at,
        created=s.created,
        superseded_at=s.superseded_at,
        exclusion=s.exclusion.value if s.exclusion else None,
    )


class SqlAlchemyLearnedEstimateSampleRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_active(self) -> list[LearnedEstimateSample]:
        rows = await self._db.scalars(
            select(_Model).where(_Model.superseded_at.is_(None)).order_by(_Model.id)
        )
        return [_to_entity(r) for r in rows]

    async def get_active_by_project_ids(
        self, project_ids: list[int]
    ) -> list[LearnedEstimateSample]:
        if not project_ids:
            return []
        rows = await self._db.scalars(
            select(_Model)
            .where(_Model.superseded_at.is_(None), _Model.project_id.in_(project_ids))
            .order_by(_Model.id)
        )
        return [_to_entity(r) for r in rows]

    async def get_active_by_order_ids(self, order_ids: list[int]) -> list[LearnedEstimateSample]:
        if not order_ids:
            return []
        rows = await self._db.scalars(
            select(_Model)
            .where(_Model.superseded_at.is_(None), _Model.production_order_id.in_(order_ids))
            .order_by(_Model.id)
        )
        return [_to_entity(r) for r in rows]

    async def add(self, sample: LearnedEstimateSample) -> LearnedEstimateSample:
        orm = _to_model(sample)
        self._db.add(orm)
        await self._db.flush()
        return _to_entity(orm)

    async def mark_superseded(self, sample_ids: list[int], at: datetime) -> None:
        if not sample_ids:
            return
        await self._db.execute(
            update(_Model).where(_Model.id.in_(sample_ids)).values(superseded_at=at)
        )

    async def get_completed_order_ids_without_sample(self, limit: int) -> list[int]:
        active = select(_Model.production_order_id).where(
            _Model.superseded_at.is_(None), _Model.production_order_id.is_not(None)
        )
        rows = await self._db.scalars(
            select(ProductionOrderOrmModel.id)
            .where(
                ProductionOrderOrmModel.status == ProductionOrderStatus.COMPLETED.value,
                ProductionOrderOrmModel.id.not_in(active),
            )
            .order_by(ProductionOrderOrmModel.actual_end, ProductionOrderOrmModel.id)
            .limit(limit)
        )
        return list(rows)

    async def get_sample_ids_of_reopened_orders(self) -> list[int]:
        rows = await self._db.scalars(
            select(_Model.id)
            .join(ProductionOrderOrmModel, ProductionOrderOrmModel.id == _Model.production_order_id)
            .where(
                _Model.superseded_at.is_(None),
                ProductionOrderOrmModel.status != ProductionOrderStatus.COMPLETED.value,
            )
        )
        return list(rows)

    async def get_order_ids_with_newer_assessment(self) -> list[int]:
        a = ManufacturingAssessmentOrmModel
        rows = await self._db.scalars(
            select(_Model.production_order_id)
            .join(a, a.production_order_id == _Model.production_order_id)
            .where(
                _Model.superseded_at.is_(None),
                a.superseded_at.is_(None),
                a.created > _Model.created,
            )
        )
        return [r for r in rows if r is not None]

    async def get_manual_order_ids_worked_between(
        self, start: datetime, end: datetime
    ) -> list[int]:
        o = ProductionOrderOrmModel
        rows = await self._db.scalars(
            select(o.id).where(
                o.machine_id.is_(None),
                o.actual_start.is_not(None),
                o.actual_start < end,
                or_(o.actual_end.is_(None), and_(o.actual_end > start)),
            )
        )
        return list(rows)
