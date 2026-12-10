"""
ORM models of what planning knows about a person: the planning row (default
shift, daily maximum, plannable share), the absences per day and the shift
exceptions per day. All of them belong to a user and go with it. No config
imports.
"""

from datetime import date
from datetime import datetime
from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy import Date
from sqlalchemy import DateTime
from sqlalchemy import ForeignKey
from sqlalchemy import Integer
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column
from sqlalchemy.orm import relationship

from src.modules.platform.adapters.outbound.persistence.models.base import Base
from src.modules.platform.adapters.outbound.persistence.models.percent_type import PercentType

if TYPE_CHECKING:
    from src.modules.platform.adapters.outbound.persistence.models.user_model import UserOrmModel


class PersonPlanningOrmModel(Base):
    __tablename__ = "person_planning_table"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, nullable=False)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("user_table.id", name="fk_person_planning_user_id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    default_shift_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey(
            "shift_table.id", name="fk_person_planning_default_shift_id", ondelete="SET NULL"
        ),
        nullable=True,
        index=True,
    )
    max_daily_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    plannable_share: Mapped[float] = mapped_column(PercentType, nullable=False)
    changed: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    changed_by_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("user_table.id", name="fk_person_planning_changed_by_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )


class PersonAbsenceOrmModel(Base):
    __tablename__ = "person_absence_table"
    __table_args__ = (
        sa.UniqueConstraint("user_id", "absence_date", name="uq_person_absence_user_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, nullable=False)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("user_table.id", name="fk_person_absence_user_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    absence_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    # Minutes absent on that day; NULL is the whole day.
    minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    entered_by_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("user_table.id", name="fk_person_absence_entered_by_id"),
        nullable=False,
        index=True,
    )
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    entered_by: Mapped["UserOrmModel"] = relationship(
        "src.modules.platform.adapters.outbound.persistence.models.user_model.UserOrmModel",
        foreign_keys=[entered_by_id],
        lazy="raise_on_sql",
    )


class PersonShiftExceptionOrmModel(Base):
    __tablename__ = "person_shift_exception_table"
    __table_args__ = (
        sa.UniqueConstraint(
            "user_id", "exception_date", name="uq_person_shift_exception_user_date"
        ),
        sa.CheckConstraint(
            "shift_id IS NOT NULL OR extra_minutes IS NOT NULL",
            name="ck_person_shift_exception_shift_or_minutes",
        ),
        sa.CheckConstraint(
            "extra_minutes IS NULL OR extra_minutes > 0",
            name="ck_person_shift_exception_extra_minutes_positive",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, nullable=False)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("user_table.id", name="fk_person_shift_exception_user_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    exception_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    # The shift worked that day; NULL keeps the default shift.
    shift_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey(
            "shift_table.id", name="fk_person_shift_exception_shift_id", ondelete="RESTRICT"
        ),
        nullable=True,
        index=True,
    )
    # Minutes on top of the day's shift; NULL adds none.
    extra_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    entered_by_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("user_table.id", name="fk_person_shift_exception_entered_by_id"),
        nullable=False,
        index=True,
    )
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    entered_by: Mapped["UserOrmModel"] = relationship(
        "src.modules.platform.adapters.outbound.persistence.models.user_model.UserOrmModel",
        foreign_keys=[entered_by_id],
        lazy="raise_on_sql",
    )
