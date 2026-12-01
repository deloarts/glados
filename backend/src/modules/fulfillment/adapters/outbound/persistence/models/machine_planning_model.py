"""
ORM model of what planning knows about a machine beyond its calendar: the
tending load, the default unattended share, the plannable share and the
unattended hours. One row per machine, created on the first edit. No
config imports.
"""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON
from sqlalchemy import DateTime
from sqlalchemy import ForeignKey
from sqlalchemy import Integer
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column

from src.modules.platform.adapters.outbound.persistence.models.base import Base
from src.modules.platform.adapters.outbound.persistence.models.percent_type import PercentType


class MachinePlanningOrmModel(Base):
    __tablename__ = "machine_planning_table"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, nullable=False)
    machine_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey(
            "production_machine_table.id",
            name="fk_machine_planning_machine_id",
            ondelete="CASCADE",
        ),
        nullable=False,
        unique=True,
    )
    tending_load: Mapped[float] = mapped_column(PercentType, nullable=False)
    default_unattended_share: Mapped[float] = mapped_column(PercentType, nullable=False)
    plannable_share: Mapped[float] = mapped_column(PercentType, nullable=False)
    # weekday (str "0"=Monday..str "6"=Sunday) -> intervals
    # (repositories/_calendar_hours.py)
    unattended_weekly_hours: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    changed: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    changed_by_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("user_table.id", name="fk_machine_planning_changed_by_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
