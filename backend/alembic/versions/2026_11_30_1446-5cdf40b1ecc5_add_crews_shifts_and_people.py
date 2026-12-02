"""add crews, shifts and people

Revision ID: 5cdf40b1ecc5
Revises: 63adca26a053
Create Date: 2026-11-30 14:46:00.000000

Adds what planning knows about people: shift_table (working hours per
weekday in the shape of a machine calendar), crew_table with its members
(crew_member_table, with the lead flag) and the fabrication and inspection
methods its members are qualified for (crew_fabrication_method_table,
crew_inspection_method_table), person_planning_table (a person's default
shift, daily maximum and plannable share) and person_absence_table (one row
per person and day, the whole day or some minutes). A person's rows go with
the user, a crew's links go with the crew or the method, and deleting a
shift only empties the default shift that pointed to it.

Adds machine_planning_table, one row per machine with the tending load, the
default unattended share, the plannable share and the unattended hours.

Adds persons_required (default 1) to fabrication_method_table and
inspection_method_table, a nullable unattended_share to lot_step_table and a
nullable actual_unattended_share to manufacturing_assessment_table. Existing
rows take the default or stay empty; no data is converted.

Downgrade drops the added tables and columns.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "5cdf40b1ecc5"
down_revision: str | None = "63adca26a053"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_PERCENT = sa.Numeric(7, 3, asdecimal=False)

# (table, column, type, nullable, server default)
_ADDED_COLUMNS: tuple[tuple[str, str, sa.types.TypeEngine[object], bool, str | None], ...] = (
    ("fabrication_method_table", "persons_required", sa.Integer(), False, "1"),
    ("inspection_method_table", "persons_required", sa.Integer(), False, "1"),
    ("lot_step_table", "unattended_share", _PERCENT, True, None),
    ("manufacturing_assessment_table", "actual_unattended_share", _PERCENT, True, None),
)

# Created in this order, dropped in the reverse one.
_TABLES = (
    "shift_table",
    "crew_table",
    "crew_member_table",
    "crew_fabrication_method_table",
    "crew_inspection_method_table",
    "person_planning_table",
    "person_absence_table",
    "machine_planning_table",
)


def _has_table(table: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(table)


def _columns(table: str) -> set[str]:
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(table)}


def _audited_columns(prefix: str) -> list[sa.Column[object]]:
    """The created, changed, changelog, archive, order and changed-by columns
    a crew and a shift share."""
    return [
        sa.Column("created", sa.DateTime(timezone=True), nullable=False),
        sa.Column("changed", sa.DateTime(timezone=True), nullable=True),
        sa.Column("changes", sa.JSON(), nullable=False),
        sa.Column("archived", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("note", sa.String(), nullable=True),
        sa.Column("creator_id", sa.Integer(), nullable=False),
        sa.Column("changed_by_id", sa.Integer(), nullable=True),
        sa.Column("public_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(["creator_id"], ["user_table.id"], name=f"fk_{prefix}_creator_id"),
        sa.ForeignKeyConstraint(
            ["changed_by_id"], ["user_table.id"], name=f"fk_{prefix}_table_changed_by_id"
        ),
    ]


def _index(table: str, column: str, *, unique: bool = False) -> None:
    op.create_index(op.f(f"ix_{table}_{column}"), table, [column], unique=unique)


def _create_shift() -> None:
    op.create_table(
        "shift_table",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("weekly_hours", sa.JSON(), nullable=False),
        *_audited_columns("shift"),
        sa.PrimaryKeyConstraint("id"),
    )
    for column in ("name", "creator_id", "changed_by_id"):
        _index("shift_table", column)
    _index("shift_table", "public_id", unique=True)


def _create_crew() -> None:
    op.create_table(
        "crew_table",
        sa.Column("id", sa.Integer(), nullable=False),
        *_audited_columns("crew"),
        sa.PrimaryKeyConstraint("id"),
    )
    for column in ("name", "creator_id", "changed_by_id"):
        _index("crew_table", column)
    _index("crew_table", "public_id", unique=True)


def _create_crew_member() -> None:
    op.create_table(
        "crew_member_table",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("crew_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("is_lead", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("public_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["crew_id"], ["crew_table.id"], name="fk_crew_member_crew_id", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["user_table.id"], name="fk_crew_member_user_id", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("crew_id", "user_id", name="uq_crew_member_crew_user"),
    )
    _index("crew_member_table", "user_id")
    _index("crew_member_table", "public_id", unique=True)


def _create_crew_method(table: str, method: str) -> None:
    short = table.removesuffix("_table")
    op.create_table(
        table,
        sa.Column("crew_id", sa.Integer(), nullable=False),
        sa.Column(f"{method}_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["crew_id"], ["crew_table.id"], name=f"fk_{short}_crew_id", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            [f"{method}_id"],
            [f"{method}_table.id"],
            name=f"fk_{short}_{method}_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("crew_id", f"{method}_id"),
    )
    _index(table, f"{method}_id")


def _create_person_planning() -> None:
    op.create_table(
        "person_planning_table",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("default_shift_id", sa.Integer(), nullable=True),
        sa.Column("max_daily_minutes", sa.Integer(), nullable=True),
        sa.Column("plannable_share", _PERCENT, nullable=False),
        sa.Column("changed", sa.DateTime(timezone=True), nullable=True),
        sa.Column("changed_by_id", sa.Integer(), nullable=True),
        sa.Column("public_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["user_table.id"], name="fk_person_planning_user_id", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["default_shift_id"],
            ["shift_table.id"],
            name="fk_person_planning_default_shift_id",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["changed_by_id"],
            ["user_table.id"],
            name="fk_person_planning_changed_by_id",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", name="uq_person_planning_user_id"),
    )
    _index("person_planning_table", "default_shift_id")
    _index("person_planning_table", "changed_by_id")
    _index("person_planning_table", "public_id", unique=True)


def _create_person_absence() -> None:
    op.create_table(
        "person_absence_table",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("absence_date", sa.Date(), nullable=False),
        sa.Column("minutes", sa.Integer(), nullable=True),
        sa.Column("entered_by_id", sa.Integer(), nullable=False),
        sa.Column("created", sa.DateTime(timezone=True), nullable=False),
        sa.Column("public_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["user_table.id"], name="fk_person_absence_user_id", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["entered_by_id"], ["user_table.id"], name="fk_person_absence_entered_by_id"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "absence_date", name="uq_person_absence_user_date"),
    )
    for column in ("user_id", "absence_date", "entered_by_id"):
        _index("person_absence_table", column)
    _index("person_absence_table", "public_id", unique=True)


def _create_machine_planning() -> None:
    op.create_table(
        "machine_planning_table",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("machine_id", sa.Integer(), nullable=False),
        sa.Column("tending_load", _PERCENT, nullable=False),
        sa.Column("default_unattended_share", _PERCENT, nullable=False),
        sa.Column("plannable_share", _PERCENT, nullable=False),
        sa.Column("unattended_weekly_hours", sa.JSON(), nullable=False),
        sa.Column("changed", sa.DateTime(timezone=True), nullable=True),
        sa.Column("changed_by_id", sa.Integer(), nullable=True),
        sa.Column("public_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["machine_id"],
            ["production_machine_table.id"],
            name="fk_machine_planning_machine_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["changed_by_id"],
            ["user_table.id"],
            name="fk_machine_planning_changed_by_id",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("machine_id", name="uq_machine_planning_machine_id"),
    )
    _index("machine_planning_table", "changed_by_id")
    _index("machine_planning_table", "public_id", unique=True)


_CREATORS = {
    "shift_table": _create_shift,
    "crew_table": _create_crew,
    "crew_member_table": _create_crew_member,
    "crew_fabrication_method_table": lambda: _create_crew_method(
        "crew_fabrication_method_table", "fabrication_method"
    ),
    "crew_inspection_method_table": lambda: _create_crew_method(
        "crew_inspection_method_table", "inspection_method"
    ),
    "person_planning_table": _create_person_planning,
    "person_absence_table": _create_person_absence,
    "machine_planning_table": _create_machine_planning,
}


def upgrade() -> None:
    for table in _TABLES:
        if not _has_table(table):
            _CREATORS[table]()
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
    for table in reversed(_TABLES):
        if _has_table(table):
            op.drop_table(table)
