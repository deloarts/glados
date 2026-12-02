"""add learned estimates

Revision ID: 524286577a43
Revises: 5cdf40b1ecc5
Create Date: 2026-12-01 12:00:00.000000

Adds learned_estimate_sample_table, one active row per completed production
order with its key, how long it actually took and every estimate it had at
completion. A superseded row is kept; at most one row per order is active,
through a partial unique index. Deleting the order, its project or its made
item only empties the reference.

Adds a nullable expected_complexity to lot_position_table, a nullable
qa_time_budget to project_table, and the learning settings to
admin_planning_settings with their defaults: learning_mode (show_only),
learning_anchor_weight (2), learning_half_life_days (182),
learning_revision_threshold (25 percent) and learning_min_samples (3).
Existing rows take the defaults or stay empty; no data is converted. The
samples of orders completed before this revision are written by the
learning sample job once the application runs.

Downgrade drops the added table and columns.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "524286577a43"
down_revision: str | None = "5cdf40b1ecc5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_PERCENT = sa.Numeric(7, 3, asdecimal=False)
_QUANTITY = sa.Numeric(18, 6, asdecimal=False)
_TABLE = "learned_estimate_sample_table"

# (table, column, type, nullable, server default)
_ADDED_COLUMNS: tuple[tuple[str, str, sa.types.TypeEngine[object], bool, str | None], ...] = (
    ("lot_position_table", "expected_complexity", sa.String(), True, None),
    ("project_table", "qa_time_budget", sa.Integer(), True, None),
    ("admin_planning_settings", "learning_mode", sa.String(), False, "show_only"),
    ("admin_planning_settings", "learning_anchor_weight", sa.Integer(), False, "2"),
    ("admin_planning_settings", "learning_half_life_days", sa.Integer(), False, "182"),
    ("admin_planning_settings", "learning_revision_threshold", _PERCENT, False, "25.0"),
    ("admin_planning_settings", "learning_min_samples", sa.Integer(), False, "3"),
)


def _has_table(table: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(table)


def _columns(table: str) -> set[str]:
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(table)}


def _index(column: str, *, unique: bool = False) -> None:
    op.create_index(op.f(f"ix_{_TABLE}_{column}"), _TABLE, [column], unique=unique)


def _create_samples() -> None:
    minutes = sa.Float()
    op.create_table(
        _TABLE,
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("production_order_id", sa.Integer(), nullable=True),
        sa.Column("production_order_number", sa.String(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("made_item_id", sa.Integer(), nullable=True),
        sa.Column("part_number", sa.String(), nullable=True),
        sa.Column("revision", sa.String(), server_default="", nullable=False),
        sa.Column("method_keys", sa.Text(), nullable=False),
        sa.Column("is_inspection", sa.Boolean(), nullable=False),
        sa.Column("expected_complexity", sa.String(), nullable=True),
        sa.Column("assessed_complexity", sa.String(), nullable=True),
        sa.Column("source", sa.String(), nullable=False),
        sa.Column("actual_setup_minutes", minutes, nullable=True),
        sa.Column("actual_attended_minutes", minutes, nullable=True),
        sa.Column("actual_unattended_minutes", minutes, nullable=True),
        sa.Column("actual_total_minutes", minutes, nullable=False),
        sa.Column("pieces", _QUANTITY, nullable=False),
        sa.Column("quantity", _QUANTITY, nullable=False),
        sa.Column("pdm_setup_minutes", minutes, nullable=True),
        sa.Column("pdm_minutes_per_piece", minutes, nullable=True),
        sa.Column("glados_setup_minutes", minutes, nullable=True),
        sa.Column("glados_minutes_per_piece", minutes, nullable=True),
        sa.Column("budget_minutes_per_piece", minutes, nullable=True),
        sa.Column("planner_minutes", minutes, nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created", sa.DateTime(timezone=True), nullable=False),
        sa.Column("superseded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("exclusion", sa.String(), nullable=True),
        sa.Column("public_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["production_order_id"],
            ["production_order_table.id"],
            name="fk_learned_estimate_sample_production_order_id",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["project_table.id"],
            name="fk_learned_estimate_sample_project_id",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["made_item_id"],
            ["made_item_table.id"],
            name="fk_learned_estimate_sample_made_item_id",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_learned_estimate_sample_table_production_order_id",
        _TABLE,
        ["production_order_id"],
        unique=True,
        postgresql_where=sa.text("superseded_at IS NULL"),
        sqlite_where=sa.text("superseded_at IS NULL"),
    )
    for column in ("project_id", "made_item_id", "part_number"):
        _index(column)
    _index("public_id", unique=True)


def upgrade() -> None:
    if not _has_table(_TABLE):
        _create_samples()
    for table, column, type_, nullable, default in _ADDED_COLUMNS:
        if _has_table(table) and column not in _columns(table):
            with op.batch_alter_table(table) as batch:
                batch.add_column(
                    sa.Column(column, type_, nullable=nullable, server_default=default)
                )


def downgrade() -> None:
    for table, column, _type, _nullable, _default in reversed(_ADDED_COLUMNS):
        if _has_table(table) and column in _columns(table):
            with op.batch_alter_table(table) as batch:
                batch.drop_column(column)
    if _has_table(_TABLE):
        op.drop_table(_TABLE)
