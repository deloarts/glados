"""add lot release and expected setup

Revision ID: 853984893b3f
Revises: 40d7e2d28448
Create Date: 2026-12-22 19:00:00.000000

Adds the release of a lot and the expected setup of an order. A production
lot gets released_at, when it was released to the floor, and
released_by_id, the planner who released it (None for a release by the
release mode). A production order gets expected_setup_minutes and
expected_setup_predecessor_order_id, the order that stood before it on its
machine when the setup was entered. The planning settings get release_mode
(automatic). Every existing lot that is not completed, canceled or scrapped
is stamped released, with no planner, so the upgrade keeps each order in
its place in the queue and every committed order on a released lot. Release
applies to the lots created afterwards.

Downgrade drops the new columns with their keys and indexes, and the
release stamps with them.
"""

from collections.abc import Sequence
from datetime import UTC
from datetime import datetime

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "853984893b3f"
down_revision: str | None = "40d7e2d28448"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_LOT = "production_lot_table"
_ORDER = "production_order_table"
_PLANNING = "admin_planning_settings"
_TERMINAL_LOT_STATUSES = ("completed", "canceled", "scrapped")

_lots = sa.table(
    _LOT,
    sa.column("status", sa.String),
    sa.column("released_at", sa.DateTime(timezone=True)),
)

# (table, column, referenced table, foreign key, index)
_REFERENCES = (
    (
        _LOT,
        "released_by_id",
        "user_table",
        "fk_production_lot_released_by_id",
        "ix_production_lot_table_released_by_id",
    ),
    (
        _ORDER,
        "expected_setup_predecessor_order_id",
        _ORDER,
        "fk_production_order_expected_setup_predecessor_order_id",
        "ix_production_order_table_expected_setup_predecessor_order_id",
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


def _add_reference(table: str, column: str, target: str, fk_name: str, index_name: str) -> None:
    """Adds a nullable reference with its named foreign key, which sets it
    to NULL when the referenced row goes, and its index. SQLite cannot add a
    constraint in place, hence the batch."""
    if not _has_table(table):
        return
    if column not in _columns(table):
        with op.batch_alter_table(table) as batch:
            batch.add_column(sa.Column(column, sa.Integer(), nullable=True))
            batch.create_foreign_key(fk_name, target, [column], ["id"], ondelete="SET NULL")
    if not _has_index(table, index_name):
        op.create_index(index_name, table, [column], unique=False)


def _drop_reference(table: str, column: str, fk_name: str, index_name: str) -> None:
    if not _has_table(table):
        return
    if _has_index(table, index_name):
        op.drop_index(index_name, table_name=table)
    if column in _columns(table):
        with op.batch_alter_table(table) as batch:
            if _has_foreign_key(table, fk_name):
                batch.drop_constraint(fk_name, type_="foreignkey")
            batch.drop_column(column)


def _release_existing_lots() -> None:
    """Stamps every open lot released by the release mode. A second run
    finds no open lot without a stamp and changes nothing."""
    if "released_at" not in _columns(_LOT):
        return
    op.execute(
        _lots.update()
        .where(_lots.c.released_at.is_(None))
        .where(_lots.c.status.not_in(_TERMINAL_LOT_STATUSES))
        .values(released_at=datetime.now(UTC))
    )


def upgrade() -> None:
    _add_columns(_LOT, [sa.Column("released_at", sa.DateTime(timezone=True), nullable=True)])
    _add_columns(_ORDER, [sa.Column("expected_setup_minutes", sa.Integer(), nullable=True)])
    for table, column, target, fk_name, index_name in _REFERENCES:
        _add_reference(table, column, target, fk_name, index_name)
    _add_columns(
        _PLANNING,
        [sa.Column("release_mode", sa.String(), nullable=False, server_default="automatic")],
    )
    _release_existing_lots()


def downgrade() -> None:
    _drop_columns(_PLANNING, ["release_mode"])
    for table, column, _target, fk_name, index_name in _REFERENCES:
        _drop_reference(table, column, fk_name, index_name)
    _drop_columns(_ORDER, ["expected_setup_minutes"])
    _drop_columns(_LOT, ["released_at"])
