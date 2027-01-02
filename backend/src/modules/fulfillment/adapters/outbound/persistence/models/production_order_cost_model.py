"""
ORM model of the frozen production order costs, one active row per completed
order. A superseded row is kept. Deleting the order, its project or its made
item only empties the reference. A rate a row was computed with cannot be
deleted.
"""

from datetime import datetime

from sqlalchemy import Boolean
from sqlalchemy import DateTime
from sqlalchemy import Float
from sqlalchemy import ForeignKey
from sqlalchemy import Index
from sqlalchemy import Integer
from sqlalchemy import String
from sqlalchemy import text
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column

from src.modules.platform.adapters.outbound.persistence.models.base import Base


class ProductionOrderCostOrmModel(Base):
    __tablename__ = "production_order_cost_table"
    __table_args__ = (
        Index(
            "uq_production_order_cost_active",
            "production_order_id",
            unique=True,
            postgresql_where=text("superseded_at IS NULL"),
            sqlite_where=text("superseded_at IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, nullable=False)
    production_order_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey(
            "production_order_table.id",
            name="fk_production_order_cost_order_id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )
    production_order_number: Mapped[str] = mapped_column(String, nullable=False)
    sample_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("learned_estimate_sample_table.id", name="fk_production_order_cost_sample_id"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey(
            "project_table.id", name="fk_production_order_cost_project_id", ondelete="SET NULL"
        ),
        nullable=True,
        index=True,
    )
    made_item_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey(
            "made_item_table.id", name="fk_production_order_cost_made_item_id", ondelete="SET NULL"
        ),
        nullable=True,
        index=True,
    )
    machine_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("production_machine_table.id", name="fk_production_order_cost_machine_id"),
        nullable=True,
        index=True,
    )
    machine_rate_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("cost_rate_table.id", name="fk_production_order_cost_machine_rate_id"),
        nullable=True,
        index=True,
    )
    labour_rate_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("cost_rate_table.id", name="fk_production_order_cost_labour_rate_id"),
        nullable=False,
        index=True,
    )
    # Net cents per hour, as applied.
    machine_hourly: Mapped[int] = mapped_column(Integer, nullable=False)
    labour_hourly: Mapped[int] = mapped_column(Integer, nullable=False)
    tending_load: Mapped[float] = mapped_column(Float, nullable=False)
    persons: Mapped[float] = mapped_column(Float, nullable=False)
    setup_minutes: Mapped[float] = mapped_column(Float, nullable=False)
    attended_minutes: Mapped[float] = mapped_column(Float, nullable=False)
    unattended_minutes: Mapped[float] = mapped_column(Float, nullable=False)
    split_estimated: Mapped[bool] = mapped_column(Boolean, nullable=False)
    # Net cents.
    machine_setup: Mapped[int] = mapped_column(Integer, nullable=False)
    machine_attended: Mapped[int] = mapped_column(Integer, nullable=False)
    machine_unattended: Mapped[int] = mapped_column(Integer, nullable=False)
    labour_setup: Mapped[int] = mapped_column(Integer, nullable=False)
    labour_attended: Mapped[int] = mapped_column(Integer, nullable=False)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
