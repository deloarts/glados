"""add production commitments

Revision ID: a6945dbd9cfe
Revises: 9132dffdaac9
Create Date: 2026-12-16 13:04:00.000000

Adds the commitment of an order and of a lot promise. A production order
gets committed_plan_id, the plan that committed it, and committed_day, the
day the floor was told it runs. A lot promise row gets committed_finish,
first_committed_finish and committed_plan_id. Plan entries may now lack a
planned start, since an amendment records an order a planner moved by hand
before the next dating. The planning settings get commit_stale_working_days
(2) and dispatch_tolerance (3) and lose the unused scheduler_mode; the
production settings lose frozen_window_hours, since the commitment now keeps
the floor's week stable. A stored promise whose reason was a frozen window
reads as pinned until the next walk recomputes it, since the reason is gone.
Every existing order and promise starts uncommitted.

Downgrade deletes the committed and amendment plans with their rows, which
earlier code cannot read, drops the new columns, makes the entry's planned
start required again and restores scheduler_mode and frozen_window_hours
with their defaults.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a6945dbd9cfe"
down_revision: str | None = "9132dffdaac9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ORDER = "production_order_table"
_PROMISE = "lot_promise_status_table"
_PLAN = "production_plan_table"
_ENTRY = "production_plan_entry_table"
_LOT = "production_plan_lot_table"
_PLANNING = "admin_planning_settings"
_PRODUCTION = "admin_production_settings"

# The plan kinds this revision introduces.
_COMMIT_KINDS = "('committed', 'amendment')"

# The stored promise rows, whose reason may name the frozen window.
_PROMISE_TABLES = (_PROMISE, "project_promise_status_table")

# (table, column, foreign key, index, delete rule)
_PLAN_REFERENCES = (
    (
        _ORDER,
        "committed_plan_id",
        "fk_production_order_committed_plan_id",
        "ix_production_order_table_committed_plan_id",
        None,
    ),
    (
        _PROMISE,
        "committed_plan_id",
        "fk_lot_promise_status_committed_plan_id",
        "ix_lot_promise_status_table_committed_plan_id",
        "SET NULL",
    ),
)


def _has_table(table: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(table)


def _columns(table: str) -> set[str]:
    if not _has_table(table):
        return set()
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(table)}


def _has_index(table: str, name: str) -> bool:
    return any(i["name"] == name for i in sa.inspect(op.get_bind()).get_indexes(table))


def _has_foreign_key(table: str, name: str) -> bool:
    return any(fk["name"] == name for fk in sa.inspect(op.get_bind()).get_foreign_keys(table))


def _add_columns(table: str, columns: list[sa.Column[object]]) -> None:
    missing = [c for c in columns if c.name not in _columns(table)]
    if _has_table(table) and missing:
        with op.batch_alter_table(table) as batch:
            for column in missing:
                batch.add_column(column)


def _drop_columns(table: str, names: list[str]) -> None:
    present = [n for n in names if n in _columns(table)]
    if present:
        with op.batch_alter_table(table) as batch:
            for name in present:
                batch.drop_column(name)


def _add_plan_reference(
    table: str, column: str, fk_name: str, index_name: str, ondelete: str | None
) -> None:
    """Adds a nullable plan reference with its named foreign key and index.
    SQLite cannot add a constraint in place, hence the batch."""
    if not _has_table(table):
        return
    if column not in _columns(table):
        with op.batch_alter_table(table) as batch:
            batch.add_column(sa.Column(column, sa.Integer(), nullable=True))
            batch.create_foreign_key(fk_name, _PLAN, [column], ["id"], ondelete=ondelete)
    if not _has_index(table, index_name):
        op.create_index(index_name, table, [column], unique=False)


def _drop_plan_reference(table: str, column: str, fk_name: str, index_name: str) -> None:
    if not _has_table(table):
        return
    if _has_index(table, index_name):
        op.drop_index(index_name, table_name=table)
    if column in _columns(table):
        with op.batch_alter_table(table) as batch:
            if _has_foreign_key(table, fk_name):
                batch.drop_constraint(fk_name, type_="foreignkey")
            batch.drop_column(column)


def _set_entry_start_nullable(nullable: bool) -> None:
    if "planned_start" in _columns(_ENTRY):
        with op.batch_alter_table(_ENTRY) as batch:
            batch.alter_column(
                "planned_start", existing_type=sa.DateTime(timezone=True), nullable=nullable
            )


def upgrade() -> None:
    for table, column, fk_name, index_name, ondelete in _PLAN_REFERENCES:
        _add_plan_reference(table, column, fk_name, index_name, ondelete)
    _add_columns(_ORDER, [sa.Column("committed_day", sa.Date(), nullable=True)])
    _add_columns(
        _PROMISE,
        [
            sa.Column("committed_finish", sa.DateTime(timezone=True), nullable=True),
            sa.Column("first_committed_finish", sa.DateTime(timezone=True), nullable=True),
        ],
    )
    _set_entry_start_nullable(True)
    _add_columns(
        _PLANNING,
        [
            sa.Column(
                "commit_stale_working_days", sa.Integer(), nullable=False, server_default="2"
            ),
            sa.Column("dispatch_tolerance", sa.Integer(), nullable=False, server_default="3"),
        ],
    )
    _drop_columns(_PLANNING, ["scheduler_mode"])
    _drop_columns(_PRODUCTION, ["frozen_window_hours"])
    for table in _PROMISE_TABLES:
        if "reason" in _columns(table):
            op.execute(sa.text(f"UPDATE {table} SET reason = 'pinned' WHERE reason = 'frozen'"))


def _delete_commit_plans() -> None:
    """Deletes the committed and amendment plans with their rows. The
    references to them are dropped before, so nothing points at them."""
    if not _has_table(_PLAN):
        return
    plan_ids = f"SELECT id FROM {_PLAN} WHERE kind IN {_COMMIT_KINDS}"
    for table in (_ENTRY, _LOT):
        if _has_table(table):
            op.execute(sa.text(f"DELETE FROM {table} WHERE plan_id IN ({plan_ids})"))
    op.execute(sa.text(f"DELETE FROM {_PLAN} WHERE kind IN {_COMMIT_KINDS}"))


def downgrade() -> None:
    _add_columns(
        _PRODUCTION,
        [sa.Column("frozen_window_hours", sa.Integer(), nullable=False, server_default="0")],
    )
    _add_columns(
        _PLANNING,
        [sa.Column("scheduler_mode", sa.String(), nullable=False, server_default="current")],
    )
    _drop_columns(_PLANNING, ["commit_stale_working_days", "dispatch_tolerance"])
    for table, column, fk_name, index_name, _ondelete in _PLAN_REFERENCES:
        _drop_plan_reference(table, column, fk_name, index_name)
    _drop_columns(_ORDER, ["committed_day"])
    _drop_columns(_PROMISE, ["committed_finish", "first_committed_finish"])
    _delete_commit_plans()
    if _has_table(_ENTRY):
        # Only amendments write an entry without a start, and they are gone.
        op.execute(sa.text(f"DELETE FROM {_ENTRY} WHERE planned_start IS NULL"))
    _set_entry_start_nullable(False)
