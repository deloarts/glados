"""
SQLAlchemy ORM models of the stored lot and project promises, one row per
lot and one per project. Deleting the lot or the project deletes its row; a
deleted deciding position or lot only empties the reference.
"""

from datetime import date
from datetime import datetime

from sqlalchemy import Boolean
from sqlalchemy import Date
from sqlalchemy import DateTime
from sqlalchemy import ForeignKey
from sqlalchemy import Integer
from sqlalchemy import String
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column

from src.modules.platform.adapters.outbound.persistence.models.base import Base


class LotPromiseStatusOrmModel(Base):
    __tablename__ = "lot_promise_status_table"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, nullable=False)
    lot_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey(
            "production_lot_table.id", name="fk_lot_promise_status_lot_id", ondelete="CASCADE"
        ),
        nullable=False,
        unique=True,
        index=True,
    )
    # PromiseStatus
    status: Mapped[str] = mapped_column(String, nullable=False)
    # PromiseReason
    reason: Mapped[str] = mapped_column(String, nullable=False)
    deciding_position_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey(
            "lot_position_table.id",
            name="fk_lot_promise_status_deciding_position_id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )
    estimated: Mapped[bool] = mapped_column(Boolean, nullable=False)
    assumed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    forecast_finish: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    target_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status_since: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    pending_status: Mapped[str | None] = mapped_column(String, nullable=True)
    pending_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    walk_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    frozen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # The forecast finish a planner committed to, the first one ever
    # committed, which is never overwritten, and the plan that committed it.
    # The status walk never writes them.
    committed_finish: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    first_committed_finish: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    committed_plan_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey(
            "production_plan_table.id",
            name="fk_lot_promise_status_committed_plan_id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )


class ProjectPromiseStatusOrmModel(Base):
    __tablename__ = "project_promise_status_table"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, nullable=False)
    project_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey(
            "project_table.id", name="fk_project_promise_status_project_id", ondelete="CASCADE"
        ),
        nullable=False,
        unique=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(String, nullable=False)
    reason: Mapped[str] = mapped_column(String, nullable=False)
    deciding_lot_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey(
            "production_lot_table.id",
            name="fk_project_promise_status_deciding_lot_id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )
    estimated: Mapped[bool] = mapped_column(Boolean, nullable=False)
    assumed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    forecast_finish: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    target_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    lot_count: Mapped[int] = mapped_column(Integer, nullable=False)
    green_lot_count: Mapped[int] = mapped_column(Integer, nullable=False)
    status_since: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    pending_status: Mapped[str | None] = mapped_column(String, nullable=True)
    pending_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    walk_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    frozen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
