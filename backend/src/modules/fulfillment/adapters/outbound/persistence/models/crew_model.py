"""
ORM models of a crew: the crew row, its members with the lead flag, and
the fabrication and inspection methods its members are qualified for. No
config imports.
"""

from datetime import datetime
from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy import Boolean
from sqlalchemy import DateTime
from sqlalchemy import ForeignKey
from sqlalchemy import Integer
from sqlalchemy import String
from sqlalchemy.ext.mutable import MutableList
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column
from sqlalchemy.orm import relationship
from sqlalchemy.sql import false

from src.modules.platform.adapters.outbound.persistence.models.base import Base
from src.modules.platform.adapters.outbound.persistence.models.changed_by_columns import (
    ChangedByColumns,
)
from src.modules.platform.adapters.outbound.persistence.models.changelog_type import ChangelogType

if TYPE_CHECKING:
    from src.modules.catalogue.adapters.outbound.persistence.models.fabrication_method_model import (
        FabricationMethodOrmModel,
    )
    from src.modules.catalogue.adapters.outbound.persistence.models.inspection_method_model import (
        InspectionMethodOrmModel,
    )
    from src.modules.platform.adapters.outbound.persistence.models.user_model import UserOrmModel

crew_fabrication_method_table = sa.Table(
    "crew_fabrication_method_table",
    Base.metadata,
    sa.Column(
        "crew_id",
        Integer,
        ForeignKey("crew_table.id", name="fk_crew_fabrication_method_crew_id", ondelete="CASCADE"),
        primary_key=True,
    ),
    sa.Column(
        "fabrication_method_id",
        Integer,
        ForeignKey(
            "fabrication_method_table.id",
            name="fk_crew_fabrication_method_fabrication_method_id",
            ondelete="CASCADE",
        ),
        primary_key=True,
        index=True,
    ),
)

crew_inspection_method_table = sa.Table(
    "crew_inspection_method_table",
    Base.metadata,
    sa.Column(
        "crew_id",
        Integer,
        ForeignKey("crew_table.id", name="fk_crew_inspection_method_crew_id", ondelete="CASCADE"),
        primary_key=True,
    ),
    sa.Column(
        "inspection_method_id",
        Integer,
        ForeignKey(
            "inspection_method_table.id",
            name="fk_crew_inspection_method_inspection_method_id",
            ondelete="CASCADE",
        ),
        primary_key=True,
        index=True,
    ),
)


class CrewMemberOrmModel(Base):
    __tablename__ = "crew_member_table"
    __table_args__ = (sa.UniqueConstraint("crew_id", "user_id", name="uq_crew_member_crew_user"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, nullable=False)
    crew_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("crew_table.id", name="fk_crew_member_crew_id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("user_table.id", name="fk_crew_member_user_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    is_lead: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )

    user: Mapped["UserOrmModel"] = relationship(
        "src.modules.platform.adapters.outbound.persistence.models.user_model.UserOrmModel",
        foreign_keys=[user_id],
        lazy="raise_on_sql",
    )


class CrewOrmModel(ChangedByColumns, Base):
    __tablename__ = "crew_table"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, nullable=False)
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    changed: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    changes: Mapped[list[str]] = mapped_column(
        MutableList.as_mutable(ChangelogType), nullable=False, default=[]
    )
    archived: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")

    name: Mapped[str] = mapped_column(String, nullable=False, index=True)
    note: Mapped[str | None] = mapped_column(String, nullable=True)

    creator_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("user_table.id", name="fk_crew_creator_id"),
        nullable=False,
        index=True,
    )
    creator: Mapped["UserOrmModel"] = relationship(
        "src.modules.platform.adapters.outbound.persistence.models.user_model.UserOrmModel",
        foreign_keys=[creator_id],
        lazy="raise_on_sql",
    )

    members: Mapped[list[CrewMemberOrmModel]] = relationship(
        CrewMemberOrmModel,
        order_by=CrewMemberOrmModel.id,
        cascade="all, delete-orphan",
        lazy="raise_on_sql",
    )
    fabrication_methods: Mapped[list["FabricationMethodOrmModel"]] = relationship(
        "src.modules.catalogue.adapters.outbound.persistence.models.fabrication_method_model.FabricationMethodOrmModel",
        secondary=crew_fabrication_method_table,
        order_by="FabricationMethodOrmModel.id",
        lazy="raise_on_sql",
    )
    inspection_methods: Mapped[list["InspectionMethodOrmModel"]] = relationship(
        "src.modules.catalogue.adapters.outbound.persistence.models.inspection_method_model.InspectionMethodOrmModel",
        secondary=crew_inspection_method_table,
        order_by="InspectionMethodOrmModel.id",
        lazy="raise_on_sql",
    )
