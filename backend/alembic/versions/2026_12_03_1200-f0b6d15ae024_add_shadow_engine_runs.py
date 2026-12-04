"""add shadow engine runs

Revision ID: f0b6d15ae024
Revises: 524286577a43
Create Date: 2026-12-03 12:00:00.000000

Adds to production_plan_table what a shadow run of the constructive engine
records: input_hash (the SHA-256 of its snapshot), snapshot (the compressed
snapshot), run_time_ms and score (the run's findings as JSON), all nullable,
so the baseline rows already recorded keep them empty. An index on kind and
created finds the latest plan of a kind.

Adds scheduler_mode (current) and engine_time_budget_seconds (10) to
admin_planning_settings with their defaults, so the stored singleton keeps
today's scheduler and no data is converted.

Downgrade drops the index and the added columns.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f0b6d15ae024"
down_revision: str | None = "524286577a43"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_PLANS = "production_plan_table"
_KIND_CREATED = "ix_production_plan_table_kind_created"

# (table, column, type, nullable, server default)
_ADDED_COLUMNS: tuple[tuple[str, str, sa.types.TypeEngine[object], bool, str | None], ...] = (
    (_PLANS, "input_hash", sa.String(length=64), True, None),
    (_PLANS, "snapshot", sa.LargeBinary(), True, None),
    (_PLANS, "run_time_ms", sa.Integer(), True, None),
    (_PLANS, "score", sa.JSON(), True, None),
    ("admin_planning_settings", "scheduler_mode", sa.String(), False, "current"),
    ("admin_planning_settings", "engine_time_budget_seconds", sa.Integer(), False, "10"),
)


def _has_table(table: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(table)


def _columns(table: str) -> set[str]:
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(table)}


def _indexes(table: str) -> set[str]:
    return {i["name"] for i in sa.inspect(op.get_bind()).get_indexes(table) if i["name"]}


def upgrade() -> None:
    for table, column, type_, nullable, default in _ADDED_COLUMNS:
        if _has_table(table) and column not in _columns(table):
            with op.batch_alter_table(table) as batch:
                batch.add_column(
                    sa.Column(column, type_, nullable=nullable, server_default=default)
                )
    if _has_table(_PLANS) and _KIND_CREATED not in _indexes(_PLANS):
        op.create_index(_KIND_CREATED, _PLANS, ["kind", "created"])


def downgrade() -> None:
    if _has_table(_PLANS) and _KIND_CREATED in _indexes(_PLANS):
        op.drop_index(_KIND_CREATED, table_name=_PLANS)
    for table, column, _type, _nullable, _default in reversed(_ADDED_COLUMNS):
        if _has_table(table) and column in _columns(table):
            with op.batch_alter_table(table) as batch:
                batch.drop_column(column)
