"""
Concrete implementation of IPersonPlanningRepository using SQLAlchemy.
"""

from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.fulfillment.adapters.outbound.persistence.models.machine_planning_model import (
    MachinePlanningOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.person_planning_model import (
    PersonAbsenceOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.person_planning_model import (
    PersonPlanningOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.person_planning_model import (
    PersonShiftExceptionOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories._calendar_hours import (
    weekly_from_json,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories._calendar_hours import (
    weekly_to_json,
)
from src.modules.fulfillment.domain.entities.machine_planning import MachinePlanning
from src.modules.fulfillment.domain.entities.person_planning import PersonAbsence
from src.modules.fulfillment.domain.entities.person_planning import PersonPlanning
from src.modules.fulfillment.domain.entities.person_planning import PersonShiftException
from src.modules.platform.adapters.outbound.persistence.mapping_common import utc_aware
from src.modules.platform.adapters.outbound.persistence.user_loading import load_user


def _person_to_entity(orm: PersonPlanningOrmModel) -> PersonPlanning:
    return PersonPlanning(
        id=orm.id,
        public_id=orm.public_id,
        user_id=orm.user_id,
        default_shift_id=orm.default_shift_id,
        max_daily_minutes=orm.max_daily_minutes,
        plannable_share=orm.plannable_share,
        changed=utc_aware(orm.changed),
        changed_by_id=orm.changed_by_id,
    )


def _absence_to_entity(orm: PersonAbsenceOrmModel) -> PersonAbsence:
    return PersonAbsence(
        id=orm.id,
        public_id=orm.public_id,
        user_id=orm.user_id,
        absence_date=orm.absence_date,
        minutes=orm.minutes,
        entered_by_id=orm.entered_by_id,
        created=utc_aware(orm.created),
        entered_by_full_name=orm.entered_by.full_name if orm.entered_by else "",
    )


def _shift_exception_to_entity(orm: PersonShiftExceptionOrmModel) -> PersonShiftException:
    return PersonShiftException(
        id=orm.id,
        public_id=orm.public_id,
        user_id=orm.user_id,
        exception_date=orm.exception_date,
        shift_id=orm.shift_id,
        extra_minutes=orm.extra_minutes,
        entered_by_id=orm.entered_by_id,
        created=utc_aware(orm.created),
        entered_by_full_name=orm.entered_by.full_name if orm.entered_by else "",
    )


def _machine_to_entity(orm: MachinePlanningOrmModel) -> MachinePlanning:
    return MachinePlanning(
        id=orm.id,
        public_id=orm.public_id,
        machine_id=orm.machine_id,
        tending_load=orm.tending_load,
        default_unattended_share=orm.default_unattended_share,
        plannable_share=orm.plannable_share,
        unattended_weekly_hours=weekly_from_json(orm.unattended_weekly_hours),
        changed=utc_aware(orm.changed),
        changed_by_id=orm.changed_by_id,
    )


class SqlAlchemyPersonPlanningRepository:
    """Implements IPersonPlanningRepository."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_people_by_user_ids(self, user_ids: list[int]) -> list[PersonPlanning]:
        if not user_ids:
            return []
        rows = (
            await self._db.scalars(
                select(PersonPlanningOrmModel)
                .where(PersonPlanningOrmModel.user_id.in_(user_ids))
                .order_by(PersonPlanningOrmModel.user_id)
            )
        ).all()
        return [_person_to_entity(r) for r in rows]

    async def save_person(self, item: PersonPlanning) -> PersonPlanning:
        orm = await self._db.scalar(
            select(PersonPlanningOrmModel).where(PersonPlanningOrmModel.user_id == item.user_id)
        )
        if orm is None:
            orm = PersonPlanningOrmModel(user_id=item.user_id)
            self._db.add(orm)
        orm.default_shift_id = item.default_shift_id
        orm.max_daily_minutes = item.max_daily_minutes
        orm.plannable_share = item.plannable_share
        orm.changed = item.changed
        orm.changed_by_id = item.changed_by_id
        await self._db.flush()
        return _person_to_entity(orm)

    async def get_absences(
        self, user_ids: list[int] | None, date_from: date, date_to: date
    ) -> list[PersonAbsence]:
        q = (
            select(PersonAbsenceOrmModel)
            .where(PersonAbsenceOrmModel.absence_date >= date_from)
            .where(PersonAbsenceOrmModel.absence_date <= date_to)
            .options(load_user(PersonAbsenceOrmModel.entered_by))
            .order_by(PersonAbsenceOrmModel.absence_date, PersonAbsenceOrmModel.user_id)
        )
        if user_ids is not None:
            if not user_ids:
                return []
            q = q.where(PersonAbsenceOrmModel.user_id.in_(user_ids))
        return [_absence_to_entity(r) for r in (await self._db.scalars(q)).all()]

    async def get_absence_by_id(self, id: int) -> PersonAbsence | None:
        orm = await self._db.scalar(
            select(PersonAbsenceOrmModel)
            .where(PersonAbsenceOrmModel.id == id)
            .options(load_user(PersonAbsenceOrmModel.entered_by))
        )
        return _absence_to_entity(orm) if orm else None

    async def get_absence_on(self, user_id: int, day: date) -> PersonAbsence | None:
        orm = await self._db.scalar(
            select(PersonAbsenceOrmModel)
            .where(PersonAbsenceOrmModel.user_id == user_id)
            .where(PersonAbsenceOrmModel.absence_date == day)
            .options(load_user(PersonAbsenceOrmModel.entered_by))
        )
        return _absence_to_entity(orm) if orm else None

    async def save_absence(self, item: PersonAbsence) -> PersonAbsence:
        if item.id == 0:
            orm = PersonAbsenceOrmModel(
                user_id=item.user_id,
                absence_date=item.absence_date,
                minutes=item.minutes,
                entered_by_id=item.entered_by_id,
                created=item.created,
            )
            self._db.add(orm)
        else:
            found = await self._db.get(PersonAbsenceOrmModel, item.id)
            if found is None:
                raise ValueError(f"PersonAbsenceOrmModel id={item.id} not found.")
            orm = found
            orm.minutes = item.minutes
        await self._db.flush()
        saved = await self.get_absence_by_id(orm.id)
        assert saved is not None
        return saved

    async def delete_absence(self, item: PersonAbsence) -> None:
        orm = await self._db.get(PersonAbsenceOrmModel, item.id)
        if orm is not None:
            await self._db.delete(orm)
            await self._db.flush()

    async def get_shift_exceptions(
        self, user_ids: list[int] | None, date_from: date, date_to: date
    ) -> list[PersonShiftException]:
        q = (
            select(PersonShiftExceptionOrmModel)
            .where(PersonShiftExceptionOrmModel.exception_date >= date_from)
            .where(PersonShiftExceptionOrmModel.exception_date <= date_to)
            .options(load_user(PersonShiftExceptionOrmModel.entered_by))
            .order_by(
                PersonShiftExceptionOrmModel.exception_date, PersonShiftExceptionOrmModel.user_id
            )
        )
        if user_ids is not None:
            if not user_ids:
                return []
            q = q.where(PersonShiftExceptionOrmModel.user_id.in_(user_ids))
        return [_shift_exception_to_entity(r) for r in (await self._db.scalars(q)).all()]

    async def get_shift_exception_by_id(self, id: int) -> PersonShiftException | None:
        orm = await self._db.scalar(
            select(PersonShiftExceptionOrmModel)
            .where(PersonShiftExceptionOrmModel.id == id)
            .options(load_user(PersonShiftExceptionOrmModel.entered_by))
        )
        return _shift_exception_to_entity(orm) if orm else None

    async def get_shift_exception_on(self, user_id: int, day: date) -> PersonShiftException | None:
        orm = await self._db.scalar(
            select(PersonShiftExceptionOrmModel)
            .where(PersonShiftExceptionOrmModel.user_id == user_id)
            .where(PersonShiftExceptionOrmModel.exception_date == day)
            .options(load_user(PersonShiftExceptionOrmModel.entered_by))
        )
        return _shift_exception_to_entity(orm) if orm else None

    async def save_shift_exception(self, item: PersonShiftException) -> PersonShiftException:
        if item.id == 0:
            orm = PersonShiftExceptionOrmModel(
                user_id=item.user_id,
                exception_date=item.exception_date,
                shift_id=item.shift_id,
                extra_minutes=item.extra_minutes,
                entered_by_id=item.entered_by_id,
                created=item.created,
            )
            self._db.add(orm)
        else:
            found = await self._db.get(PersonShiftExceptionOrmModel, item.id)
            if found is None:
                raise ValueError(f"PersonShiftExceptionOrmModel id={item.id} not found.")
            orm = found
            orm.shift_id = item.shift_id
            orm.extra_minutes = item.extra_minutes
        await self._db.flush()
        saved = await self.get_shift_exception_by_id(orm.id)
        assert saved is not None
        return saved

    async def delete_shift_exception(self, item: PersonShiftException) -> None:
        orm = await self._db.get(PersonShiftExceptionOrmModel, item.id)
        if orm is not None:
            await self._db.delete(orm)
            await self._db.flush()

    async def get_machines_by_machine_ids(self, machine_ids: list[int]) -> list[MachinePlanning]:
        if not machine_ids:
            return []
        rows = (
            await self._db.scalars(
                select(MachinePlanningOrmModel)
                .where(MachinePlanningOrmModel.machine_id.in_(machine_ids))
                .order_by(MachinePlanningOrmModel.machine_id)
            )
        ).all()
        return [_machine_to_entity(r) for r in rows]

    async def save_machine(self, item: MachinePlanning) -> MachinePlanning:
        orm = await self._db.scalar(
            select(MachinePlanningOrmModel).where(
                MachinePlanningOrmModel.machine_id == item.machine_id
            )
        )
        if orm is None:
            orm = MachinePlanningOrmModel(machine_id=item.machine_id)
            self._db.add(orm)
        orm.tending_load = item.tending_load
        orm.default_unattended_share = item.default_unattended_share
        orm.plannable_share = item.plannable_share
        orm.unattended_weekly_hours = weekly_to_json(item.unattended_weekly_hours)
        orm.changed = item.changed
        orm.changed_by_id = item.changed_by_id
        await self._db.flush()
        return _machine_to_entity(orm)
