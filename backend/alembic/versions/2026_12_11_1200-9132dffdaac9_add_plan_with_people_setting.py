"""add plan with people setting

Revision ID: 9132dffdaac9
Revises: c5d0a7b3e853
Create Date: 2026-12-11 12:00:00.000000

Adds plan_with_people to admin_planning_settings, true by default, so the
stored singleton plans with people once the experimental scheduler dates the
orders. The setting changes nothing in the current and the shadow mode, so no
data is converted.

Downgrade drops the column.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "9132dffdaac9"
down_revision: str | None = "c5d0a7b3e853"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TABLE = "admin_planning_settings"
_COLUMN = "plan_with_people"


def _has_table(table: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(table)


def _columns(table: str) -> set[str]:
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(table)}


def upgrade() -> None:
    if _has_table(_TABLE) and _COLUMN not in _columns(_TABLE):
        with op.batch_alter_table(_TABLE) as batch:
            batch.add_column(
                sa.Column(_COLUMN, sa.Boolean(), nullable=False, server_default=sa.text("true"))
            )


def downgrade() -> None:
    if _has_table(_TABLE) and _COLUMN in _columns(_TABLE):
        with op.batch_alter_table(_TABLE) as batch:
            batch.drop_column(_COLUMN)
