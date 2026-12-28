"""add production order ready_to_start

Revision ID: 2bdf561d8db8
Revises: 853984893b3f
Create Date: 2026-12-24 13:53:00.000000

Adds ready_to_start to the production order: whether Start would accept the
order on state grounds, as the global schedule walk last judged it. It is
stored so the production orders list can filter, sort and group on it in
SQL instead of computing it for every open order on every read. Every
existing row starts false; the first walk after the deployment, which the
schedule tick runs within its first minute, writes the real values, so no
data step is needed.

Downgrade drops the column.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "2bdf561d8db8"
down_revision: str | None = "853984893b3f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ORDER = "production_order_table"
_COLUMN = "ready_to_start"


def _columns(table: str) -> set[str]:
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table(table):
        return set()
    return {c["name"] for c in inspector.get_columns(table)}


def upgrade() -> None:
    columns = _columns(_ORDER)
    if not columns or _COLUMN in columns:
        return
    with op.batch_alter_table(_ORDER) as batch:
        batch.add_column(
            sa.Column(_COLUMN, sa.Boolean(), nullable=False, server_default=sa.false())
        )


def downgrade() -> None:
    if _COLUMN not in _columns(_ORDER):
        return
    with op.batch_alter_table(_ORDER) as batch:
        batch.drop_column(_COLUMN)
