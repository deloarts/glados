"""
ORM model for the hourly cost rates. One rate per machine, and one per kind
of labour, may start on a day. The two are separate partial indexes, since a
unique index never treats two empty machine references as equal.
"""

from datetime import date
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Date
from sqlalchemy import DateTime
from sqlalchemy import ForeignKey
from sqlalchemy import Index
from sqlalchemy import Integer
from sqlalchemy import String
from sqlalchemy import text
from sqlalchemy.ext.mutable import MutableList
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column
from sqlalchemy.orm import relationship

from src.modules.platform.adapters.outbound.persistence.models.base import Base
from src.modules.platform.adapters.outbound.persistence.models.changed_by_columns import (
    ChangedByColumns,
)
from src.modules.platform.adapters.outbound.persistence.models.changelog_type import ChangelogType

if TYPE_CHECKING:
    from src.modules.platform.adapters.outbound.persistence.models.user_model import UserOrmModel


class CostRateOrmModel(ChangedByColumns, Base):
    __tablename__ = "cost_rate_table"
    __table_args__ = (
        Index(
            "uq_cost_rate_machine_valid_from",
            "machine_id",
            "valid_from",
            unique=True,
            postgresql_where=text("machine_id IS NOT NULL"),
            sqlite_where=text("machine_id IS NOT NULL"),
        ),
        Index(
            "uq_cost_rate_labour_valid_from",
            "kind",
            "valid_from",
            unique=True,
            postgresql_where=text("machine_id IS NULL"),
            sqlite_where=text("machine_id IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, nullable=False)
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    changed: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    changes: Mapped[list[str]] = mapped_column(
        MutableList.as_mutable(ChangelogType), nullable=False, default=[]
    )
    kind: Mapped[str] = mapped_column(String, nullable=False)
    machine_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("production_machine_table.id", name="fk_cost_rate_machine_id"),
        nullable=True,
        index=True,
    )
    valid_from: Mapped[date] = mapped_column(Date, nullable=False)
    # Net cents per hour.
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    note: Mapped[str | None] = mapped_column(String, nullable=True)
    creator_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("user_table.id", name="fk_cost_rate_creator_id"),
        nullable=False,
        index=True,
    )
    creator: Mapped["UserOrmModel"] = relationship(
        "src.modules.platform.adapters.outbound.persistence.models.user_model.UserOrmModel",
        foreign_keys=[creator_id],
        lazy="raise_on_sql",
    )
