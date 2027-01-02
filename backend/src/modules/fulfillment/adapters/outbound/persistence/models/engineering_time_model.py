"""
ORM model of the engineering time entries of the made item revisions. A
merge moves the entries to the item it keeps. A rate an entry was costed
with cannot be deleted.
"""

from datetime import date
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Date
from sqlalchemy import DateTime
from sqlalchemy import ForeignKey
from sqlalchemy import Integer
from sqlalchemy import String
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

_USER = "src.modules.platform.adapters.outbound.persistence.models.user_model.UserOrmModel"


class EngineeringTimeOrmModel(ChangedByColumns, Base):
    __tablename__ = "engineering_time_table"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, nullable=False)
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    changed: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    changes: Mapped[list[str]] = mapped_column(
        MutableList.as_mutable(ChangelogType), nullable=False, default=[]
    )
    made_item_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("made_item_table.id", name="fk_engineering_time_made_item_id"),
        nullable=False,
        index=True,
    )
    person_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("user_table.id", name="fk_engineering_time_person_id"),
        nullable=False,
        index=True,
    )
    worked_on: Mapped[date] = mapped_column(Date, nullable=False)
    minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    source: Mapped[str] = mapped_column(String, nullable=False)
    note: Mapped[str | None] = mapped_column(String, nullable=True)
    rate_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("cost_rate_table.id", name="fk_engineering_time_rate_id"),
        nullable=True,
        index=True,
    )
    # Net cents per hour, as applied, and net cents.
    hourly: Mapped[int | None] = mapped_column(Integer, nullable=True)
    amount: Mapped[int | None] = mapped_column(Integer, nullable=True)
    creator_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("user_table.id", name="fk_engineering_time_creator_id"),
        nullable=False,
        index=True,
    )
    person: Mapped["UserOrmModel"] = relationship(
        _USER, foreign_keys=[person_id], lazy="raise_on_sql"
    )
    creator: Mapped["UserOrmModel"] = relationship(
        _USER, foreign_keys=[creator_id], lazy="raise_on_sql"
    )
