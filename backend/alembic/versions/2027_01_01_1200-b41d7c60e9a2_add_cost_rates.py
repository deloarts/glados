"""add cost rates

Revision ID: b41d7c60e9a2
Revises: 7f71691cc254
Create Date: 2027-01-01 12:00:00.000000

Adds cost_rate_table, the hourly cost rates of machines, production labour
and engineering labour, each from a day on. One rate per machine, and one
per kind of labour, may start on a day, through two partial unique indexes.
The table starts empty and no existing data changes.

Downgrade drops the table with every rate entered.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b41d7c60e9a2"
down_revision: str | None = "7f71691cc254"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TABLE = "cost_rate_table"


def _has_table() -> bool:
    return sa.inspect(op.get_bind()).has_table(_TABLE)


def upgrade() -> None:
    if _has_table():
        return
    op.create_table(
        _TABLE,
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created", sa.DateTime(timezone=True), nullable=False),
        sa.Column("changed", sa.DateTime(timezone=True), nullable=True),
        sa.Column("changes", sa.JSON(), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("machine_id", sa.Integer(), nullable=True),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("note", sa.String(), nullable=True),
        sa.Column("creator_id", sa.Integer(), nullable=False),
        sa.Column("changed_by_id", sa.Integer(), nullable=True),
        sa.Column("public_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["machine_id"], ["production_machine_table.id"], name="fk_cost_rate_machine_id"
        ),
        sa.ForeignKeyConstraint(["creator_id"], ["user_table.id"], name="fk_cost_rate_creator_id"),
        sa.ForeignKeyConstraint(
            ["changed_by_id"], ["user_table.id"], name="fk_cost_rate_table_changed_by_id"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    for column in ("machine_id", "creator_id", "changed_by_id"):
        op.create_index(f"ix_{_TABLE}_{column}", _TABLE, [column], unique=False)
    op.create_index(f"ix_{_TABLE}_public_id", _TABLE, ["public_id"], unique=True)
    op.create_index(
        "uq_cost_rate_machine_valid_from",
        _TABLE,
        ["machine_id", "valid_from"],
        unique=True,
        postgresql_where=sa.text("machine_id IS NOT NULL"),
        sqlite_where=sa.text("machine_id IS NOT NULL"),
    )
    op.create_index(
        "uq_cost_rate_labour_valid_from",
        _TABLE,
        ["kind", "valid_from"],
        unique=True,
        postgresql_where=sa.text("machine_id IS NULL"),
        sqlite_where=sa.text("machine_id IS NULL"),
    )


def downgrade() -> None:
    if _has_table():
        op.drop_table(_TABLE)
