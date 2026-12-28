"""add backup state

Revision ID: 7c1f0a94be35
Revises: 2bdf561d8db8
Create Date: 2026-12-28 15:00:00.000000

Adds backup_state, where the backend keeps what it knows about Ark, the
backup sidecar, as one JSON document per concern: the generation of the
source list, the alert record and a copy of Ark's settings. The rows are
written at runtime, so none is created here.

Downgrade drops the table. Its content is rebuilt from Ark, except the copy
of the settings, which Ark itself still holds.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "7c1f0a94be35"
down_revision: str | None = "2bdf561d8db8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TABLE = "backup_state"


def upgrade() -> None:
    if sa.inspect(op.get_bind()).has_table(_TABLE):
        return
    op.create_table(
        _TABLE,
        sa.Column("section", sa.String(), nullable=False),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.Column("changed", sa.DateTime(timezone=True), nullable=False),
        sa.Column("public_id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("section"),
    )
    op.create_index(op.f(f"ix_{_TABLE}_public_id"), _TABLE, ["public_id"], unique=True)


def downgrade() -> None:
    if sa.inspect(op.get_bind()).has_table(_TABLE):
        op.drop_table(_TABLE)
