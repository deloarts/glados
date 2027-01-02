"""
SQLAlchemy implementation of IEngineeringTimeRepository.
"""

from functools import lru_cache
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.interfaces import ORMOption

from src.modules.fulfillment.adapters.outbound.persistence.models.engineering_time_model import (
    EngineeringTimeOrmModel,
)
from src.modules.fulfillment.domain.entities.engineering_time import EngineeringTime
from src.modules.fulfillment.domain.value_objects.engineering_time_source import (
    EngineeringTimeSource,
)
from src.modules.platform.adapters.outbound.persistence.mapping_common import utc_aware
from src.modules.platform.adapters.outbound.persistence.statements import by_id
from src.modules.platform.adapters.outbound.persistence.user_loading import load_user

_Model = EngineeringTimeOrmModel


@lru_cache(maxsize=1)
def _load_options() -> tuple[ORMOption, ...]:
    """Everything _orm_to_entity() dereferences, built on first call because
    a loader option configures the mapper registry."""
    return (load_user(_Model.person), load_user(_Model.creator), load_user(_Model.changed_by))


def _orm_to_entity(orm: EngineeringTimeOrmModel) -> EngineeringTime:
    return EngineeringTime(
        id=orm.id,
        public_id=orm.public_id,
        created=utc_aware(orm.created),
        changed=utc_aware(orm.changed),
        changes=list(orm.changes or []),
        made_item_id=orm.made_item_id,
        person_id=orm.person_id,
        worked_on=orm.worked_on,
        minutes=orm.minutes,
        source=EngineeringTimeSource(orm.source),
        note=orm.note,
        rate_id=orm.rate_id,
        hourly=orm.hourly,
        amount=orm.amount,
        creator_id=orm.creator_id,
        person_full_name=orm.person.full_name if orm.person else "",
        creator_full_name=orm.creator.full_name if orm.creator else "",
        changed_by_id=orm.changed_by_id,
        changed_by_full_name=orm.changed_by.full_name if orm.changed_by else None,
    )


def _entity_to_dict(item: EngineeringTime) -> dict[str, Any]:
    return {
        "created": item.created,
        "changed": item.changed,
        "changes": item.changes,
        "made_item_id": item.made_item_id,
        "person_id": item.person_id,
        "worked_on": item.worked_on,
        "minutes": item.minutes,
        "source": item.source.value,
        "note": item.note,
        "rate_id": item.rate_id,
        "hourly": item.hourly,
        "amount": item.amount,
        "creator_id": item.creator_id,
    }


class SqlAlchemyEngineeringTimeRepository:
    """Implements IEngineeringTimeRepository."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_by_id(self, id: int) -> EngineeringTime | None:
        orm = await self._db.scalar(by_id(_Model, id, *_load_options()).limit(1))
        return _orm_to_entity(orm) if orm else None

    async def get_by_made_item_id(self, made_item_id: int) -> list[EngineeringTime]:
        rows = await self._db.scalars(
            select(_Model)
            .where(_Model.made_item_id == made_item_id)
            .order_by(_Model.worked_on.desc(), _Model.id.desc())
            .options(*_load_options())
        )
        return [_orm_to_entity(r) for r in rows]

    async def get_uncosted(self) -> list[EngineeringTime]:
        rows = await self._db.scalars(
            select(_Model)
            .where(_Model.amount.is_(None))
            .order_by(_Model.worked_on, _Model.id)
            .options(*_load_options())
        )
        return [_orm_to_entity(r) for r in rows]

    async def save(self, item: EngineeringTime) -> EngineeringTime:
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

    async def _reload(self, id: int) -> EngineeringTime:
        return _orm_to_entity(
            (await self._db.scalars(by_id(_Model, id, *_load_options(), refresh=True))).one()
        )

    async def delete(self, item: EngineeringTime) -> None:
        orm = await self._db.scalar(by_id(_Model, item.id).limit(1))
        if orm:
            await self._db.delete(orm)
            await self._db.flush()
