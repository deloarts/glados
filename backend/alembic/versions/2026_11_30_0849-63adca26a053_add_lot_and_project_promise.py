"""add lot and project promise

Revision ID: 63adca26a053
Revises: 32f4e11f40ab
Create Date: 2026-11-30 08:49:00.000000

Adds lot_promise_status_table and project_promise_status_table, one row per
lot and one per project with the buffer status of its promise, the reason
and what decided it, the forecast finish, and the hysteresis state (the
colour since when and the colour that is pending). The schedule walk fills
them on its next run; no row is written here. Deleting a lot or a project
deletes its row, and a deleted deciding position or lot only empties the
reference.

Adds forecast_finish to production_plan_lot_table, so the nightly baseline
records the promise's forecast next to the planned finish from now on;
earlier baselines keep it empty.

Adds the promise settings to admin_planning_settings with server defaults,
so the existing row takes them: buffer_margin_working_days (2),
promise_hysteresis_minutes (120), default_material_lead_days (10),
digest_mail_enabled (false) and digest_time (06:00).

Downgrade drops the two tables and the added columns.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "63adca26a053"
down_revision: str | None = "32f4e11f40ab"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SETTINGS = "admin_planning_settings"
_PLAN_LOT = "production_plan_lot_table"
_LOT = "lot_promise_status_table"
_PROJECT = "project_promise_status_table"

_SETTINGS_COLUMNS: tuple[tuple[str, sa.types.TypeEngine[object], sa.TextClause], ...] = (
    ("buffer_margin_working_days", sa.Integer(), sa.text("2")),
    ("promise_hysteresis_minutes", sa.Integer(), sa.text("120")),
    ("default_material_lead_days", sa.Integer(), sa.text("10")),
    ("digest_mail_enabled", sa.Boolean(), sa.text("false")),
    ("digest_time", sa.Time(), sa.text("'06:00:00'")),
)


def _has_table(table: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(table)


def _columns(table: str) -> set[str]:
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(table)}


def _status_columns() -> list[sa.Column[object]]:
    """The columns both promise tables share."""
    return [
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("reason", sa.String(), nullable=False),
        sa.Column("estimated", sa.Boolean(), nullable=False),
        sa.Column("assumed", sa.Boolean(), nullable=False),
        sa.Column("forecast_finish", sa.DateTime(timezone=True), nullable=True),
        sa.Column("target_date", sa.Date(), nullable=True),
        sa.Column("status_since", sa.DateTime(timezone=True), nullable=False),
        sa.Column("pending_status", sa.String(), nullable=True),
        sa.Column("pending_since", sa.DateTime(timezone=True), nullable=True),
        sa.Column("walk_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("frozen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("public_id", sa.Uuid(), nullable=False),
    ]


def upgrade() -> None:
    if not _has_table(_LOT):
        op.create_table(
            _LOT,
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("lot_id", sa.Integer(), nullable=False),
            sa.Column("deciding_position_id", sa.Integer(), nullable=True),
            *_status_columns(),
            sa.ForeignKeyConstraint(
                ["lot_id"],
                ["production_lot_table.id"],
                name="fk_lot_promise_status_lot_id",
                ondelete="CASCADE",
            ),
            sa.ForeignKeyConstraint(
                ["deciding_position_id"],
                ["lot_position_table.id"],
                name="fk_lot_promise_status_deciding_position_id",
                ondelete="SET NULL",
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(op.f(f"ix_{_LOT}_public_id"), _LOT, ["public_id"], unique=True)
        op.create_index(op.f(f"ix_{_LOT}_lot_id"), _LOT, ["lot_id"], unique=True)
        op.create_index(
            op.f(f"ix_{_LOT}_deciding_position_id"), _LOT, ["deciding_position_id"], unique=False
        )

    if not _has_table(_PROJECT):
        op.create_table(
            _PROJECT,
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("project_id", sa.Integer(), nullable=False),
            sa.Column("deciding_lot_id", sa.Integer(), nullable=True),
            sa.Column("lot_count", sa.Integer(), nullable=False),
            sa.Column("green_lot_count", sa.Integer(), nullable=False),
            *_status_columns(),
            sa.ForeignKeyConstraint(
                ["project_id"],
                ["project_table.id"],
                name="fk_project_promise_status_project_id",
                ondelete="CASCADE",
            ),
            sa.ForeignKeyConstraint(
                ["deciding_lot_id"],
                ["production_lot_table.id"],
                name="fk_project_promise_status_deciding_lot_id",
                ondelete="SET NULL",
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(op.f(f"ix_{_PROJECT}_public_id"), _PROJECT, ["public_id"], unique=True)
        op.create_index(op.f(f"ix_{_PROJECT}_project_id"), _PROJECT, ["project_id"], unique=True)
        op.create_index(
            op.f(f"ix_{_PROJECT}_deciding_lot_id"), _PROJECT, ["deciding_lot_id"], unique=False
        )

    if _has_table(_PLAN_LOT) and "forecast_finish" not in _columns(_PLAN_LOT):
        with op.batch_alter_table(_PLAN_LOT) as batch:
            batch.add_column(
                sa.Column("forecast_finish", sa.DateTime(timezone=True), nullable=True)
            )

    if _has_table(_SETTINGS):
        present = _columns(_SETTINGS)
        missing = [c for c in _SETTINGS_COLUMNS if c[0] not in present]
        if missing:
            with op.batch_alter_table(_SETTINGS) as batch:
                for name, type_, default in missing:
                    batch.add_column(sa.Column(name, type_, server_default=default, nullable=False))


def downgrade() -> None:
    if _has_table(_SETTINGS):
        present = _columns(_SETTINGS)
        dropped = [c[0] for c in _SETTINGS_COLUMNS if c[0] in present]
        if dropped:
            with op.batch_alter_table(_SETTINGS) as batch:
                for name in dropped:
                    batch.drop_column(name)
    if _has_table(_PLAN_LOT) and "forecast_finish" in _columns(_PLAN_LOT):
        with op.batch_alter_table(_PLAN_LOT) as batch:
            batch.drop_column("forecast_finish")
    for table in (_PROJECT, _LOT):
        if _has_table(table):
            op.drop_table(table)
