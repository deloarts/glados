"""
ORM model for backup_state: what Glados remembers about Ark, the backup
sidecar, as one JSON document per concern (see backup_state.py). It is kept
in the database so that a restore brings it back with the data.
"""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON
from sqlalchemy import DateTime
from sqlalchemy import String
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column

from src.modules.platform.adapters.outbound.persistence.models.base import Base


class BackupStateOrmModel(Base):
    __tablename__ = "backup_state"

    section: Mapped[str] = mapped_column(String, primary_key=True)
    data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    changed: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
