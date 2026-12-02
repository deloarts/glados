"""
SQLAlchemy ORM model of the learning samples, one active row per completed
production order. A superseded row is kept. Deleting the order only empties
the reference; the order number stays as a snapshot, so the training data
outlives it.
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
from src.modules.platform.adapters.outbound.persistence.models.quantity_type import QuantityType
from src.modules.platform.adapters.outbound.persistence.models.string_list_type import (
    StringListType,
)


class LearnedEstimateSampleOrmModel(Base):
    __tablename__ = "learned_estimate_sample_table"
    __table_args__ = (
        Index(
            "ix_learned_estimate_sample_table_production_order_id",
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
            name="fk_learned_estimate_sample_production_order_id",
            ondelete="SET NULL",
        ),
        nullable=True,
    )
    production_order_number: Mapped[str] = mapped_column(String, nullable=False)
    project_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey(
            "project_table.id", name="fk_learned_estimate_sample_project_id", ondelete="SET NULL"
        ),
        nullable=True,
        index=True,
    )
    made_item_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey(
            "made_item_table.id",
            name="fk_learned_estimate_sample_made_item_id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )
    part_number: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
    revision: Mapped[str] = mapped_column(String, nullable=False, server_default="")
    method_keys: Mapped[list[str]] = mapped_column(StringListType, nullable=False)
    is_inspection: Mapped[bool] = mapped_column(Boolean, nullable=False)
    # ComplexityClass
    expected_complexity: Mapped[str | None] = mapped_column(String, nullable=True)
    assessed_complexity: Mapped[str | None] = mapped_column(String, nullable=True)
    # SampleSource
    source: Mapped[str] = mapped_column(String, nullable=False)
    actual_setup_minutes: Mapped[float | None] = mapped_column(Float, nullable=True)
    actual_attended_minutes: Mapped[float | None] = mapped_column(Float, nullable=True)
    actual_unattended_minutes: Mapped[float | None] = mapped_column(Float, nullable=True)
    actual_total_minutes: Mapped[float] = mapped_column(Float, nullable=False)
    pieces: Mapped[float] = mapped_column(QuantityType, nullable=False)
    quantity: Mapped[float] = mapped_column(QuantityType, nullable=False)
    pdm_setup_minutes: Mapped[float | None] = mapped_column(Float, nullable=True)
    pdm_minutes_per_piece: Mapped[float | None] = mapped_column(Float, nullable=True)
    glados_setup_minutes: Mapped[float | None] = mapped_column(Float, nullable=True)
    glados_minutes_per_piece: Mapped[float | None] = mapped_column(Float, nullable=True)
    budget_minutes_per_piece: Mapped[float | None] = mapped_column(Float, nullable=True)
    planner_minutes: Mapped[float | None] = mapped_column(Float, nullable=True)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # SampleExclusion
    exclusion: Mapped[str | None] = mapped_column(String, nullable=True)
