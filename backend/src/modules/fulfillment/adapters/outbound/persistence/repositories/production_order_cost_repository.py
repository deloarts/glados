"""
SQLAlchemy implementation of IProductionOrderCostRepository.
"""

from dataclasses import asdict
from datetime import datetime

from sqlalchemy import exists
from sqlalchemy import select
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from src.modules.fulfillment.adapters.outbound.persistence.models.learned_estimate_sample_model import (
    LearnedEstimateSampleOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.production_order_cost_model import (
    ProductionOrderCostOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.production_order_model import (
    ProductionOrderOrmModel,
)
from src.modules.fulfillment.domain.entities.production_order_cost import CostParts
from src.modules.fulfillment.domain.entities.production_order_cost import CostTerms
from src.modules.fulfillment.domain.entities.production_order_cost import ProductionOrderCost
from src.modules.fulfillment.domain.entities.production_order_cost import WorkMinutes
from src.modules.fulfillment.ports.outbound.repositories.production_order_cost_repository import (
    UncostedOrder,
)
from src.modules.platform.adapters.outbound.persistence.mapping_common import utc_aware

_Model = ProductionOrderCostOrmModel
_Sample = LearnedEstimateSampleOrmModel


def _to_entity(o: _Model) -> ProductionOrderCost:
    return ProductionOrderCost(
        id=o.id,
        public_id=o.public_id,
        production_order_id=o.production_order_id,
        production_order_number=o.production_order_number,
        sample_id=o.sample_id,
        project_id=o.project_id,
        made_item_id=o.made_item_id,
        machine_id=o.machine_id,
        terms=CostTerms(
            machine_rate_id=o.machine_rate_id,
            machine_hourly=o.machine_hourly,
            labour_rate_id=o.labour_rate_id,
            labour_hourly=o.labour_hourly,
            tending_load=o.tending_load,
            persons=o.persons,
        ),
        minutes=WorkMinutes(
            setup=o.setup_minutes,
            attended=o.attended_minutes,
            unattended=o.unattended_minutes,
            split_estimated=o.split_estimated,
        ),
        parts=CostParts(
            machine_setup=o.machine_setup,
            machine_attended=o.machine_attended,
            machine_unattended=o.machine_unattended,
            labour_setup=o.labour_setup,
            labour_attended=o.labour_attended,
        ),
        completed_at=utc_aware(o.completed_at),
        created=utc_aware(o.created),
        superseded_at=utc_aware(o.superseded_at),
    )


def _to_model(c: ProductionOrderCost) -> _Model:
    return _Model(
        public_id=c.public_id,
        production_order_id=c.production_order_id,
        production_order_number=c.production_order_number,
        sample_id=c.sample_id,
        project_id=c.project_id,
        made_item_id=c.made_item_id,
        machine_id=c.machine_id,
        setup_minutes=c.minutes.setup,
        attended_minutes=c.minutes.attended,
        unattended_minutes=c.minutes.unattended,
        split_estimated=c.minutes.split_estimated,
        completed_at=c.completed_at,
        created=c.created,
        superseded_at=c.superseded_at,
        **asdict(c.terms),
        **asdict(c.parts),
    )


class SqlAlchemyProductionOrderCostRepository:
    """Implements IProductionOrderCostRepository."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def add(self, cost: ProductionOrderCost) -> ProductionOrderCost:
        orm = _to_model(cost)
        self._db.add(orm)
        await self._db.flush()
        return _to_entity(orm)

    async def supersede_outdated(self, at: datetime) -> int:
        ids = list(
            await self._db.scalars(
                select(_Model.id)
                .join(_Sample, _Sample.id == _Model.sample_id)
                .where(_Model.superseded_at.is_(None), _Sample.superseded_at.is_not(None))
            )
        )
        if ids:
            await self._db.execute(
                update(_Model).where(_Model.id.in_(ids)).values(superseded_at=at)
            )
        return len(ids)

    async def get_uncosted(self) -> list[UncostedOrder]:
        costed = exists().where(
            _Model.production_order_id == _Sample.production_order_id,
            _Model.superseded_at.is_(None),
        )
        rows = await self._db.execute(
            select(
                ProductionOrderOrmModel.id,
                ProductionOrderOrmModel.machine_id,
                _Sample.completed_at,
            )
            .join(_Sample, _Sample.production_order_id == ProductionOrderOrmModel.id)
            .where(
                _Sample.superseded_at.is_(None),
                _Sample.actual_total_minutes > 0,
                ~costed,
            )
            .order_by(_Sample.completed_at, ProductionOrderOrmModel.id)
        )
        return [
            UncostedOrder(order_id=id_, machine_id=machine_id, completed_at=utc_aware(completed))
            for id_, machine_id, completed in rows
        ]

    async def get_active_by_order_ids(self, order_ids: list[int]) -> list[ProductionOrderCost]:
        if not order_ids:
            return []
        rows = await self._db.scalars(
            select(_Model)
            .where(_Model.superseded_at.is_(None), _Model.production_order_id.in_(order_ids))
            .order_by(_Model.id)
        )
        return [_to_entity(r) for r in rows]

    async def get_awaiting_replacement(self) -> dict[int, ProductionOrderCost]:
        active = aliased(_Model)
        rows = await self._db.scalars(
            select(_Model)
            .where(
                _Model.superseded_at.is_not(None),
                _Model.production_order_id.is_not(None),
                ~exists().where(
                    active.production_order_id == _Model.production_order_id,
                    active.superseded_at.is_(None),
                ),
            )
            .order_by(_Model.id)
        )
        # Later rows overwrite earlier ones, so the newest of each order stays.
        return {r.production_order_id: _to_entity(r) for r in rows if r.production_order_id}

    async def get_used_rate_ids(self, rate_ids: list[int]) -> set[int]:
        used: set[int] = set()
        if not rate_ids:
            return used
        for column in (_Model.machine_rate_id, _Model.labour_rate_id):
            rows = await self._db.scalars(select(column).where(column.in_(rate_ids)).distinct())
            used |= {r for r in rows if r is not None}
        return used
