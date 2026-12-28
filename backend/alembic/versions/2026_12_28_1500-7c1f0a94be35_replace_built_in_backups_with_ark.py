"""replace the built-in backups with Ark

Revision ID: 7c1f0a94be35
Revises: 2bdf561d8db8
Create Date: 2026-12-28 15:00:00.000000

Adds backup_state, where the backend keeps what it knows about Ark, the
backup sidecar, as one JSON document per concern: the generation of the
source list, the alert record and a copy of Ark's settings. The rows are
written at runtime, so none is created here.

Drops what the built-in backups used: the run history in backup_runs and the
backup columns of admin_storage_settings. Also drops that table's S3
connection columns, which nothing writes since the connection comes from the
env.

Downgrade drops backup_state and creates the dropped table and columns again,
empty or with their defaults. The run history, the old backup schedule and
the stored S3 connection are not restored.
"""

from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "7c1f0a94be35"
down_revision: str | None = "2bdf561d8db8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_STATE = "backup_state"
_RUNS = "backup_runs"
_SETTINGS = "admin_storage_settings"


def _dropped_columns() -> list[sa.Column[Any]]:
    return [
        sa.Column("endpoint_url", sa.String(), nullable=True),
        sa.Column("public_endpoint_url", sa.String(), nullable=True),
        sa.Column("bucket_name", sa.String(), nullable=True),
        sa.Column("access_key", sa.String(), nullable=True),
        sa.Column("secret_key", sa.String(), nullable=True),
        sa.Column("region", sa.String(), nullable=True),
        sa.Column("use_ssl", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("backup_enabled", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("backup_path", sa.String(), nullable=True),
        sa.Column("backup_cron", sa.String(), nullable=True),
        sa.Column("backup_retention_count", sa.Integer(), server_default="7", nullable=False),
    ]


def _has_table(name: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(name)


def _settings_columns() -> set[str]:
    return {column["name"] for column in sa.inspect(op.get_bind()).get_columns(_SETTINGS)}


def upgrade() -> None:
    if not _has_table(_STATE):
        op.create_table(
            _STATE,
            sa.Column("section", sa.String(), nullable=False),
            sa.Column("data", sa.JSON(), nullable=False),
            sa.Column("changed", sa.DateTime(timezone=True), nullable=False),
            sa.Column("public_id", sa.Uuid(), nullable=False),
            sa.PrimaryKeyConstraint("section"),
        )
        op.create_index(op.f(f"ix_{_STATE}_public_id"), _STATE, ["public_id"], unique=True)

    if _has_table(_RUNS):
        op.drop_table(_RUNS)

    present = _settings_columns()
    columns = [column.name for column in _dropped_columns() if column.name in present]
    if columns:
        with op.batch_alter_table(_SETTINGS) as batch:
            for name in columns:
                batch.drop_column(name)


def downgrade() -> None:
    present = _settings_columns()
    columns = [column for column in _dropped_columns() if column.name not in present]
    if columns:
        with op.batch_alter_table(_SETTINGS) as batch:
            for column in columns:
                batch.add_column(column)

    if not _has_table(_RUNS):
        op.create_table(
            _RUNS,
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("slot", sa.DateTime(timezone=True), nullable=False),
            sa.Column("trigger", sa.String(), nullable=False),
            sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("status", sa.String(), nullable=False),
            sa.Column("db_key", sa.String(), nullable=True),
            sa.Column("files_key", sa.String(), nullable=True),
            sa.Column("error", sa.String(), nullable=True),
            sa.Column("worker", sa.String(), nullable=False),
            sa.Column("public_id", sa.Uuid(), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(op.f(f"ix_{_RUNS}_public_id"), _RUNS, ["public_id"], unique=True)
        op.create_index(op.f(f"ix_{_RUNS}_slot"), _RUNS, ["slot"], unique=True)

    if _has_table(_STATE):
        op.drop_table(_STATE)
