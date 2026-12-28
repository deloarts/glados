"""
ORM model for the admin_storage_settings singleton table. The connection to
the provider is not stored: it comes from the env.
"""

from sqlalchemy import Boolean
from sqlalchemy import Integer
from sqlalchemy import String
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column

from src.modules.platform.adapters.outbound.persistence.models.base import Base


class AdminStorageSettingsOrmModel(Base):
    __tablename__ = "admin_storage_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    provider: Mapped[str] = mapped_column(String, nullable=False, server_default="local")
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    disk_warning_percent: Mapped[int] = mapped_column(Integer, nullable=False, server_default="90")
