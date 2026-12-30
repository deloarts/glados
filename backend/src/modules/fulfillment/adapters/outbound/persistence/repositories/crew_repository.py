"""
Concrete implementations of ICrewRepository and IShiftRepository using
SQLAlchemy.
"""

from functools import lru_cache
from typing import Any

from sqlalchemy import func
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy.orm.interfaces import ORMOption

from src.modules.catalogue.adapters.outbound.persistence.models.fabrication_method_model import (
    FabricationMethodOrmModel,
)
from src.modules.catalogue.adapters.outbound.persistence.models.inspection_method_model import (
    InspectionMethodOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.crew_model import (
    CrewMemberOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.crew_model import CrewOrmModel
from src.modules.fulfillment.adapters.outbound.persistence.models.shift_model import ShiftOrmModel
from src.modules.fulfillment.adapters.outbound.persistence.repositories._calendar_hours import (
    weekly_from_json,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories._calendar_hours import (
    weekly_to_json,
)
from src.modules.fulfillment.domain.entities.crew import Crew
from src.modules.fulfillment.domain.entities.crew import CrewMember
from src.modules.fulfillment.domain.entities.shift import Shift
from src.modules.fulfillment.ports.outbound.repositories.crew_repository import CrewFilterDto
from src.modules.fulfillment.ports.outbound.repositories.crew_repository import ShiftFilterDto
from src.modules.platform.adapters.outbound.persistence.like_escape import contains_ci
from src.modules.platform.adapters.outbound.persistence.mapping_common import archived_kwargs
from src.modules.platform.adapters.outbound.persistence.mapping_common import utc_aware
from src.modules.platform.adapters.outbound.persistence.statements import by_id
from src.modules.platform.adapters.outbound.persistence.statements import fetch_page
from src.modules.platform.adapters.outbound.persistence.statements import load_by_ids
from src.modules.platform.adapters.outbound.persistence.user_loading import load_user
from src.shared_kernel.domain.services.list_order import ListEntry

# ── Crews ─────────────────────────────────────────────────────────────


@lru_cache(maxsize=1)
def _crew_load_options() -> tuple[ORMOption, ...]:
    """Everything _crew_to_entity dereferences. Built on first call, since a
    loader option configures the mapper registry."""
    return (
        load_user(CrewOrmModel.creator),
        load_user(CrewOrmModel.changed_by),
        load_user(CrewOrmModel.members, CrewMemberOrmModel.user),
        selectinload(CrewOrmModel.fabrication_methods),
        selectinload(CrewOrmModel.inspection_methods),
    )


def _crew_to_entity(orm: CrewOrmModel) -> Crew:
    return Crew(
        id=orm.id,
        public_id=orm.public_id,
        created=utc_aware(orm.created),
        **archived_kwargs(utc_aware(orm.changed), orm.changes, orm.archived),
        name=orm.name,
        note=orm.note,
        members=[
            CrewMember(
                user_id=m.user_id,
                is_lead=m.is_lead,
                full_name=m.user.full_name if m.user else "",
                is_active=m.user is not None and m.user.is_active,
            )
            for m in orm.members
        ],
        fabrication_method_ids=[m.id for m in orm.fabrication_methods],
        inspection_method_ids=[m.id for m in orm.inspection_methods],
        sort_order=orm.sort_order,
        creator_id=orm.creator_id,
        creator_full_name=orm.creator.full_name if orm.creator else "",
        changed_by_id=orm.changed_by_id,
        changed_by_full_name=orm.changed_by.full_name if orm.changed_by else None,
    )


def _crew_columns(item: Crew) -> dict[str, Any]:
    return {
        "created": item.created,
        "changed": item.changed,
        "changes": item.changes,
        "archived": item.archived,
        "name": item.name,
        "note": item.note,
        "sort_order": item.sort_order,
        "creator_id": item.creator_id,
    }


def _crew_page_query(filters: CrewFilterDto) -> Any:
    q = select(CrewOrmModel)
    if not filters.include_archived:
        q = q.where(CrewOrmModel.archived.is_(False))
    if filters.search:
        q = q.where(contains_ci(CrewOrmModel.name, filters.search))
    if filters.member_id:
        q = q.where(CrewOrmModel.members.any(CrewMemberOrmModel.user_id == filters.member_id))
    return q


class SqlAlchemyCrewRepository:
    """Implements ICrewRepository."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_by_id(self, id: int) -> Crew | None:
        orm = await self._db.scalar(by_id(CrewOrmModel, id, *_crew_load_options()).limit(1))
        return _crew_to_entity(orm) if orm else None

    async def get_multi(self, filters: CrewFilterDto) -> tuple[int, list[Crew]]:
        total, rows = await fetch_page(
            self._db,
            _crew_page_query(filters),
            filters.skip,
            filters.limit,
            CrewOrmModel.sort_order,
            CrewOrmModel.id,
            options=_crew_load_options(),
        )
        return total, [_crew_to_entity(r) for r in rows]

    async def get_all(self) -> list[Crew]:
        rows = (
            await self._db.scalars(
                select(CrewOrmModel)
                .where(CrewOrmModel.archived.is_(False))
                .options(*_crew_load_options())
                .order_by(CrewOrmModel.sort_order, CrewOrmModel.id)
            )
        ).all()
        return [_crew_to_entity(r) for r in rows]

    async def get_list_order(self) -> list[ListEntry]:
        m = CrewOrmModel
        rows = (await self._db.execute(select(m.id, m.sort_order, m.archived))).all()
        return [ListEntry(id_, sort_order, archived) for id_, sort_order, archived in rows]

    async def next_sort_order(self) -> int:
        current = await self._db.scalar(select(func.max(CrewOrmModel.sort_order)))
        return 0 if current is None else current + 1

    async def set_sort_orders(self, sort_orders: dict[int, int]) -> None:
        """Writes through the ORM, so live updates see the change."""
        for row_id, sort_order in sort_orders.items():
            orm = await self._db.get(CrewOrmModel, row_id)
            if orm is not None:
                orm.sort_order = sort_order
        await self._db.flush()

    async def save(self, item: Crew) -> Crew:
        if item.id == 0:
            orm = CrewOrmModel(**_crew_columns(item))
            orm.members = []
        else:
            existing = await self._fetch_for_update(item.id)
            if existing is None:
                raise ValueError(f"CrewOrmModel id={item.id} not found.")
            orm = existing
            for key, value in _crew_columns(item).items():
                setattr(orm, key, value)
        self._sync_members(orm, item.members)
        orm.fabrication_methods = await load_by_ids(
            self._db, FabricationMethodOrmModel, item.fabrication_method_ids
        )
        orm.inspection_methods = await load_by_ids(
            self._db, InspectionMethodOrmModel, item.inspection_method_ids
        )
        if item.id == 0:
            self._db.add(orm)
        await self._db.flush()
        reloaded = (
            await self._db.scalars(by_id(CrewOrmModel, orm.id, *_crew_load_options(), refresh=True))
        ).one()
        return _crew_to_entity(reloaded)

    @staticmethod
    def _sync_members(orm: CrewOrmModel, members: list[CrewMember]) -> None:
        """Keeps the member rows that stay, so their ids and public ids do
        not rotate, updates their lead flag, and adds and drops the rest."""
        current = {m.user_id: m for m in orm.members}
        kept: list[CrewMemberOrmModel] = []
        for member in members:
            row = current.get(member.user_id) or CrewMemberOrmModel(user_id=member.user_id)
            row.is_lead = member.is_lead
            kept.append(row)
        orm.members = kept

    async def _fetch_for_update(self, id: int) -> CrewOrmModel | None:
        """Loads the collections with the row, since assigning a collection
        reads the old one first."""
        orm: CrewOrmModel | None = await self._db.scalar(
            select(CrewOrmModel)
            .where(CrewOrmModel.id == id)
            .options(
                selectinload(CrewOrmModel.members),
                selectinload(CrewOrmModel.fabrication_methods),
                selectinload(CrewOrmModel.inspection_methods),
            )
            .execution_options(populate_existing=True)
            .limit(1)
        )
        return orm


# ── Shifts ────────────────────────────────────────────────────────────


@lru_cache(maxsize=1)
def _shift_load_options() -> tuple[ORMOption, ...]:
    return (load_user(ShiftOrmModel.creator), load_user(ShiftOrmModel.changed_by))


def _shift_to_entity(orm: ShiftOrmModel) -> Shift:
    return Shift(
        id=orm.id,
        public_id=orm.public_id,
        created=utc_aware(orm.created),
        **archived_kwargs(utc_aware(orm.changed), orm.changes, orm.archived),
        name=orm.name,
        weekly_hours=weekly_from_json(orm.weekly_hours),
        note=orm.note,
        sort_order=orm.sort_order,
        creator_id=orm.creator_id,
        creator_full_name=orm.creator.full_name if orm.creator else "",
        changed_by_id=orm.changed_by_id,
        changed_by_full_name=orm.changed_by.full_name if orm.changed_by else None,
    )


def _shift_columns(item: Shift) -> dict[str, Any]:
    return {
        "created": item.created,
        "changed": item.changed,
        "changes": item.changes,
        "archived": item.archived,
        "name": item.name,
        "weekly_hours": weekly_to_json(item.weekly_hours),
        "note": item.note,
        "sort_order": item.sort_order,
        "creator_id": item.creator_id,
    }


class SqlAlchemyShiftRepository:
    """Implements IShiftRepository."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_by_id(self, id: int) -> Shift | None:
        orm = await self._db.scalar(by_id(ShiftOrmModel, id, *_shift_load_options()).limit(1))
        return _shift_to_entity(orm) if orm else None

    async def get_by_ids(self, ids: list[int]) -> list[Shift]:
        if not ids:
            return []
        rows = (
            await self._db.scalars(
                select(ShiftOrmModel)
                .where(ShiftOrmModel.id.in_(ids))
                .options(*_shift_load_options())
            )
        ).all()
        return [_shift_to_entity(r) for r in rows]

    async def get_multi(self, filters: ShiftFilterDto) -> tuple[int, list[Shift]]:
        q = select(ShiftOrmModel)
        if not filters.include_archived:
            q = q.where(ShiftOrmModel.archived.is_(False))
        if filters.search:
            q = q.where(contains_ci(ShiftOrmModel.name, filters.search))
        total, rows = await fetch_page(
            self._db,
            q,
            filters.skip,
            filters.limit,
            ShiftOrmModel.sort_order,
            ShiftOrmModel.id,
            options=_shift_load_options(),
        )
        return total, [_shift_to_entity(r) for r in rows]

    async def get_list_order(self) -> list[ListEntry]:
        m = ShiftOrmModel
        rows = (await self._db.execute(select(m.id, m.sort_order, m.archived))).all()
        return [ListEntry(id_, sort_order, archived) for id_, sort_order, archived in rows]

    async def next_sort_order(self) -> int:
        current = await self._db.scalar(select(func.max(ShiftOrmModel.sort_order)))
        return 0 if current is None else current + 1

    async def set_sort_orders(self, sort_orders: dict[int, int]) -> None:
        for row_id, sort_order in sort_orders.items():
            orm = await self._db.get(ShiftOrmModel, row_id)
            if orm is not None:
                orm.sort_order = sort_order
        await self._db.flush()

    async def save(self, item: Shift) -> Shift:
        if item.id == 0:
            orm = ShiftOrmModel(**_shift_columns(item))
            self._db.add(orm)
        else:
            existing = await self._db.get(ShiftOrmModel, item.id)
            if existing is None:
                raise ValueError(f"ShiftOrmModel id={item.id} not found.")
            orm = existing
            for key, value in _shift_columns(item).items():
                setattr(orm, key, value)
        await self._db.flush()
        reloaded = (
            await self._db.scalars(
                by_id(ShiftOrmModel, orm.id, *_shift_load_options(), refresh=True)
            )
        ).one()
        return _shift_to_entity(reloaded)
