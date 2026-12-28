"""
SQLAlchemy implementation of IPromiseStatusRepository. Rows are keyed by
their lot or project, so a save updates the row of that key in place or
inserts one.
"""

from typing import Any

from sqlalchemy import delete
from sqlalchemy import func
from sqlalchemy import select
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.fulfillment.adapters.outbound.persistence.models.production_lot_model import (
    ProductionLotOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.promise_status_model import (
    LotPromiseStatusOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.promise_status_model import (
    ProjectPromiseStatusOrmModel,
)
from src.modules.fulfillment.domain.entities.promise_status import LotPromiseStatus
from src.modules.fulfillment.domain.entities.promise_status import ProjectPromiseStatus
from src.modules.fulfillment.domain.value_objects.lot_status import TERMINAL_LOT_STATUSES
from src.modules.fulfillment.domain.value_objects.lot_status import LotStatus
from src.modules.fulfillment.domain.value_objects.promise_status import PromiseReason
from src.modules.fulfillment.domain.value_objects.promise_status import PromiseStatus

_WITHOUT_PROMISE = sorted({LotStatus.DRAFT, *TERMINAL_LOT_STATUSES})


def _lot_to_entity(o: LotPromiseStatusOrmModel) -> LotPromiseStatus:
    return LotPromiseStatus(
        id=o.id,
        public_id=o.public_id,
        lot_id=o.lot_id,
        status=PromiseStatus(o.status),
        reason=PromiseReason(o.reason),
        deciding_position_id=o.deciding_position_id,
        estimated=o.estimated,
        assumed=o.assumed,
        forecast_finish=o.forecast_finish,
        target_date=o.target_date,
        status_since=o.status_since,
        pending_status=PromiseStatus(o.pending_status) if o.pending_status else None,
        pending_since=o.pending_since,
        walk_at=o.walk_at,
        computed_at=o.computed_at,
        frozen_at=o.frozen_at,
    )


def _project_to_entity(o: ProjectPromiseStatusOrmModel) -> ProjectPromiseStatus:
    return ProjectPromiseStatus(
        id=o.id,
        public_id=o.public_id,
        project_id=o.project_id,
        status=PromiseStatus(o.status),
        reason=PromiseReason(o.reason),
        deciding_lot_id=o.deciding_lot_id,
        estimated=o.estimated,
        assumed=o.assumed,
        forecast_finish=o.forecast_finish,
        target_date=o.target_date,
        lot_count=o.lot_count,
        green_lot_count=o.green_lot_count,
        status_since=o.status_since,
        pending_status=PromiseStatus(o.pending_status) if o.pending_status else None,
        pending_since=o.pending_since,
        walk_at=o.walk_at,
        computed_at=o.computed_at,
        frozen_at=o.frozen_at,
    )


def _common(s: LotPromiseStatus | ProjectPromiseStatus) -> dict[str, Any]:
    return {
        "status": s.status.value,
        "reason": s.reason.value,
        "estimated": s.estimated,
        "assumed": s.assumed,
        "forecast_finish": s.forecast_finish,
        "target_date": s.target_date,
        "status_since": s.status_since,
        "pending_status": s.pending_status.value if s.pending_status else None,
        "pending_since": s.pending_since,
        "walk_at": s.walk_at,
        "computed_at": s.computed_at,
        "frozen_at": s.frozen_at,
    }


class SqlAlchemyPromiseStatusRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_open_lot_ids(self) -> list[int]:
        rows = await self._db.scalars(
            select(ProductionLotOrmModel.id)
            .where(ProductionLotOrmModel.status.notin_(_WITHOUT_PROMISE))
            .order_by(ProductionLotOrmModel.id)
        )
        return list(rows.all())

    async def get_completed_lot_ids(self) -> set[int]:
        rows = await self._db.scalars(
            select(LotPromiseStatusOrmModel.lot_id)
            .join(
                ProductionLotOrmModel,
                ProductionLotOrmModel.id == LotPromiseStatusOrmModel.lot_id,
            )
            .where(ProductionLotOrmModel.status == LotStatus.COMPLETED.value)
        )
        return set(rows.all())

    async def get_all_lot_statuses(self) -> list[LotPromiseStatus]:
        rows = await self._db.scalars(
            select(LotPromiseStatusOrmModel).order_by(LotPromiseStatusOrmModel.lot_id)
        )
        return [_lot_to_entity(o) for o in rows.all()]

    async def get_lot_statuses_by_lot_ids(self, lot_ids: list[int]) -> list[LotPromiseStatus]:
        if not lot_ids:
            return []
        rows = await self._db.scalars(
            select(LotPromiseStatusOrmModel)
            .where(LotPromiseStatusOrmModel.lot_id.in_(lot_ids))
            .order_by(LotPromiseStatusOrmModel.lot_id)
        )
        return [_lot_to_entity(o) for o in rows.all()]

    async def get_lot_ids_with_status(self, status: PromiseStatus) -> list[int]:
        rows = await self._db.scalars(
            select(LotPromiseStatusOrmModel.lot_id)
            .where(
                LotPromiseStatusOrmModel.status == status.value,
                LotPromiseStatusOrmModel.frozen_at.is_(None),
            )
            .order_by(LotPromiseStatusOrmModel.lot_id)
        )
        return list(rows.all())

    async def get_all_project_statuses(self) -> list[ProjectPromiseStatus]:
        rows = await self._db.scalars(
            select(ProjectPromiseStatusOrmModel).order_by(ProjectPromiseStatusOrmModel.project_id)
        )
        return [_project_to_entity(o) for o in rows.all()]

    async def get_project_statuses_by_project_ids(
        self, project_ids: list[int]
    ) -> list[ProjectPromiseStatus]:
        if not project_ids:
            return []
        rows = await self._db.scalars(
            select(ProjectPromiseStatusOrmModel)
            .where(ProjectPromiseStatusOrmModel.project_id.in_(project_ids))
            .order_by(ProjectPromiseStatusOrmModel.project_id)
        )
        return [_project_to_entity(o) for o in rows.all()]

    async def save_lot_statuses(self, statuses: list[LotPromiseStatus]) -> None:
        if not statuses:
            return
        existing = {
            o.lot_id: o
            for o in (
                await self._db.scalars(
                    select(LotPromiseStatusOrmModel).where(
                        LotPromiseStatusOrmModel.lot_id.in_([s.lot_id for s in statuses])
                    )
                )
            ).all()
        }
        for status in statuses:
            values = {**_common(status), "deciding_position_id": status.deciding_position_id}
            orm = existing.get(status.lot_id)
            if orm is None:
                self._db.add(LotPromiseStatusOrmModel(lot_id=status.lot_id, **values))
                continue
            for key, value in values.items():
                setattr(orm, key, value)
        await self._db.flush()

    async def mark_lot_promises_committed(
        self, plan_id: int, lot_ids: list[int] | None, *, overwrite: bool
    ) -> int:
        if lot_ids is not None and not lot_ids:
            return 0
        row = LotPromiseStatusOrmModel
        conditions = [row.frozen_at.is_(None), row.forecast_finish.is_not(None)]
        if lot_ids is not None:
            conditions.append(row.lot_id.in_(lot_ids))
        if not overwrite:
            conditions.append(row.committed_finish.is_(None))
        result = await self._db.execute(
            update(row)
            .where(*conditions)
            .values(
                committed_finish=row.forecast_finish,
                first_committed_finish=func.coalesce(
                    row.first_committed_finish, row.forecast_finish
                ),
                committed_plan_id=plan_id,
            )
            .execution_options(synchronize_session=False)
        )
        return int(getattr(result, "rowcount", 0) or 0)

    async def save_project_statuses(self, statuses: list[ProjectPromiseStatus]) -> None:
        if not statuses:
            return
        existing = {
            o.project_id: o
            for o in (
                await self._db.scalars(
                    select(ProjectPromiseStatusOrmModel).where(
                        ProjectPromiseStatusOrmModel.project_id.in_(
                            [s.project_id for s in statuses]
                        )
                    )
                )
            ).all()
        }
        for status in statuses:
            values = {
                **_common(status),
                "deciding_lot_id": status.deciding_lot_id,
                "lot_count": status.lot_count,
                "green_lot_count": status.green_lot_count,
            }
            orm = existing.get(status.project_id)
            if orm is None:
                self._db.add(ProjectPromiseStatusOrmModel(project_id=status.project_id, **values))
                continue
            for key, value in values.items():
                setattr(orm, key, value)
        await self._db.flush()

    async def delete_lot_statuses(self, lot_ids: list[int]) -> None:
        if lot_ids:
            await self._db.execute(
                delete(LotPromiseStatusOrmModel).where(LotPromiseStatusOrmModel.lot_id.in_(lot_ids))
            )

    async def delete_project_statuses(self, project_ids: list[int]) -> None:
        if project_ids:
            await self._db.execute(
                delete(ProjectPromiseStatusOrmModel).where(
                    ProjectPromiseStatusOrmModel.project_id.in_(project_ids)
                )
            )
