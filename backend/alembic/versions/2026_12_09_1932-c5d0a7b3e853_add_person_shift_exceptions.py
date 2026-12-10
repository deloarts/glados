"""add person shift exceptions

Revision ID: c5d0a7b3e853
Revises: f0b6d15ae024
Create Date: 2026-12-09 19:32:14.000000

Adds person_shift_exception_table, one row per person and day on which the
person works a named shift instead of their default shift, extra minutes on
top of the day's shift, or both. A check keeps at least one of the two set
and the extra minutes positive. A row goes with its user. A shift that a
row names cannot be deleted, since emptying the shift would either break the
check or turn the row into extra minutes on the default shift; shifts are
archived instead. The table is new, so no data is converted.

Downgrade drops the table.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c5d0a7b3e853"
down_revision: str | None = "f0b6d15ae024"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TABLE = "person_shift_exception_table"


def _has_table(table: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(table)


def _index(column: str, *, unique: bool = False) -> None:
    op.create_index(op.f(f"ix_{_TABLE}_{column}"), _TABLE, [column], unique=unique)


def upgrade() -> None:
    if _has_table(_TABLE):
        return
    op.create_table(
        _TABLE,
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("exception_date", sa.Date(), nullable=False),
        sa.Column("shift_id", sa.Integer(), nullable=True),
        sa.Column("extra_minutes", sa.Integer(), nullable=True),
        sa.Column("entered_by_id", sa.Integer(), nullable=False),
        sa.Column("created", sa.DateTime(timezone=True), nullable=False),
        sa.Column("public_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["user_table.id"],
            name="fk_person_shift_exception_user_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["shift_id"],
            ["shift_table.id"],
            name="fk_person_shift_exception_shift_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["entered_by_id"], ["user_table.id"], name="fk_person_shift_exception_entered_by_id"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id", "exception_date", name="uq_person_shift_exception_user_date"
        ),
        sa.CheckConstraint(
            "shift_id IS NOT NULL OR extra_minutes IS NOT NULL",
            name="ck_person_shift_exception_shift_or_minutes",
        ),
        sa.CheckConstraint(
            "extra_minutes IS NULL OR extra_minutes > 0",
            name="ck_person_shift_exception_extra_minutes_positive",
        ),
    )
    for column in ("user_id", "exception_date", "shift_id", "entered_by_id"):
        _index(column)
    _index("public_id", unique=True)


def downgrade() -> None:
    if _has_table(_TABLE):
        op.drop_table(_TABLE)
