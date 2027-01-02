"""
SQLAlchemy implementation of ICostRateRepository.
"""

from datetime import date
from functools import lru_cache
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.interfaces import ORMOption

from src.modules.fulfillment.adapters.outbound.persistence.models.cost_rate_model import (
    CostRateOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.engineering_time_model import (
    EngineeringTimeOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.production_order_cost_model import (
    ProductionOrderCostOrmModel,
)
from src.modules.fulfillment.domain.entities.cost_rate import CostRate
from src.modules.fulfillment.domain.value_objects.cost_rate_kind import CostRateKind
from src.modules.platform.adapters.outbound.persistence.mapping_common import utc_aware
from src.modules.platform.adapters.outbound.persistence.statements import by_id
from src.modules.platform.adapters.outbound.persistence.user_loading import load_user

_Model = CostRateOrmModel


@lru_cache(maxsize=1)
def _load_options() -> tuple[ORMOption, ...]:
    """Everything _orm_to_entity() dereferences, built on first call because
    a loader option configures the mapper registry."""
    return (load_user(_Model.creator), load_user(_Model.changed_by))


def _orm_to_entity(orm: CostRateOrmModel) -> CostRate:
    created = utc_aware(orm.created)
    assert created is not None  # non-null column
    return CostRate(
        id=orm.id,
        public_id=orm.public_id,
        created=created,
        changed=utc_aware(orm.changed),
        changes=list(orm.changes or []),
        kind=CostRateKind(orm.kind),
        machine_id=orm.machine_id,
        valid_from=orm.valid_from,
        amount=orm.amount,
        note=orm.note,
        creator_id=orm.creator_id,
        creator_full_name=orm.creator.full_name if orm.creator else "",
        changed_by_id=orm.changed_by_id,
        changed_by_full_name=orm.changed_by.full_name if orm.changed_by else None,
    )


def _entity_to_dict(item: CostRate) -> dict[str, Any]:
    return {
        "created": item.created,
        "changed": item.changed,
        "changes": item.changes,
        "kind": item.kind.value,
        "machine_id": item.machine_id,
        "valid_from": item.valid_from,
        "amount": item.amount,
        "note": item.note,
        "creator_id": item.creator_id,
    }


class SqlAlchemyCostRateRepository:
    """Implements ICostRateRepository."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_by_id(self, id: int) -> CostRate | None:
        orm = await self._db.scalar(by_id(_Model, id, *_load_options()).limit(1))
        return _orm_to_entity(orm) if orm else None

    async def get_history(self, kind: CostRateKind, machine_id: int | None) -> list[CostRate]:
        rows = await self._db.scalars(
            select(_Model)
            .where(_Model.kind == kind.value, _Model.machine_id.is_not_distinct_from(machine_id))
            .order_by(_Model.valid_from.desc())
            .options(*_load_options())
        )
        return [_orm_to_entity(r) for r in rows]

    async def get_started_by(self, day: date) -> list[CostRate]:
        rows = await self._db.scalars(
            select(_Model)
            .where(_Model.valid_from <= day)
            .order_by(_Model.valid_from)
            .options(*_load_options())
        )
        return [_orm_to_entity(r) for r in rows]

    async def get_used_ids(self, rate_ids: list[int]) -> set[int]:
        used: set[int] = set()
        if not rate_ids:
            return used
        for column in (
            ProductionOrderCostOrmModel.machine_rate_id,
            ProductionOrderCostOrmModel.labour_rate_id,
            EngineeringTimeOrmModel.rate_id,
        ):
            rows = await self._db.scalars(select(column).where(column.in_(rate_ids)).distinct())
            used |= {r for r in rows if r is not None}
        return used

    async def save(self, item: CostRate) -> CostRate:
        if item.id == 0:
            orm = _Model(**_entity_to_dict(item))
            self._db.add(orm)
            await self._db.flush()
            return await self._reload(orm.id)
        existing = (await self._db.scalars(by_id(_Model, item.id))).one()
        for key, value in _entity_to_dict(item).items():
            setattr(existing, key, value)
        await self._db.flush()
        return await self._reload(item.id)

    async def _reload(self, id: int) -> CostRate:
        return _orm_to_entity(
            (await self._db.scalars(by_id(_Model, id, *_load_options(), refresh=True))).one()
        )

    async def delete(self, item: CostRate) -> None:
        orm = await self._db.scalar(by_id(_Model, item.id).limit(1))
        if orm:
            await self._db.delete(orm)
            await self._db.flush()
