"""add cost rates and cost permissions

Revision ID: b41d7c60e9a2
Revises: 7f71691cc254
Create Date: 2027-01-01 12:00:00.000000

Adds cost_rate_table, the hourly cost rates of machines, production labour
and engineering labour, each from a day on. One rate per machine, and one
per kind of labour, may start on a day, through two partial unique indexes.
The table starts empty.

Adds production_order_cost_table, the frozen machine and labour cost of each
completed production order with the rates it was computed with. At most one
row per order is active. It starts empty too, and a background job fills it
once rates cover the orders' completion days.

Adds engineering_time_table, the time people spent designing each made item
revision, with the engineering rate and the cost frozen when a rate covers
the day. It starts empty.

Also hands out the new permissions read:costs and write:costs, without which
nobody sees a price any more. Users and groups that hold write:orders get
both, and those that hold write:projects or manage:projects get read:costs.
Personal access tokens, API keys and the service accounts behind the keys are
left alone, since someone chose what each of them may do.

Downgrade drops the three tables with every rate, cost and engineering time
entered, and takes both permissions from every user, group and token, including grants made by hand.
"""

from collections.abc import Callable
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b41d7c60e9a2"
down_revision: str | None = "7f71691cc254"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TABLE = "cost_rate_table"
_COSTS = "production_order_cost_table"
_ENGINEERING = "engineering_time_table"

_READ = "read:costs"
_WRITE = "write:costs"
_PERMISSION_TABLES = ("user_table", "user_group_table", "pat_table", "api_key_table")


def _has_table(name: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(name)


def _rewrite_permissions(
    table: str, change: Callable[[list[str]], list[str]], *, people_only: bool = False
) -> None:
    """Stores what `change` makes of each row's permission list, skipping
    rows it leaves alone and values that are no list, and with `people_only`
    the service accounts of API keys."""
    bind = op.get_bind()
    if not sa.inspect(bind).has_table(table):
        return
    rows = sa.table(
        table,
        sa.column("id", sa.Integer),
        sa.column("permissions", sa.JSON),
        sa.column("is_service_account", sa.Boolean),
    )
    query = sa.select(rows.c.id, rows.c.permissions)
    if people_only:
        query = query.where(rows.c.is_service_account.is_(False))
    for row_id, held in bind.execute(query).all():
        if not isinstance(held, list):
            continue
        wanted = change(held)
        if wanted != held:
            bind.execute(rows.update().where(rows.c.id == row_id).values(permissions=wanted))


def _granted(held: list[str]) -> list[str]:
    wanted: list[str] = []
    if "write:orders" in held:
        wanted = [_READ, _WRITE]
    elif "write:projects" in held or "manage:projects" in held:
        wanted = [_READ]
    return held + [permission for permission in wanted if permission not in held]


def _revoked(held: list[str]) -> list[str]:
    return [permission for permission in held if permission not in (_READ, _WRITE)]


def _create_rates() -> None:
    if _has_table(_TABLE):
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


def _create_order_costs() -> None:
    if _has_table(_COSTS):
        return
    op.create_table(
        _COSTS,
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("production_order_id", sa.Integer(), nullable=True),
        sa.Column("production_order_number", sa.String(), nullable=False),
        sa.Column("sample_id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("made_item_id", sa.Integer(), nullable=True),
        sa.Column("machine_id", sa.Integer(), nullable=True),
        sa.Column("machine_rate_id", sa.Integer(), nullable=True),
        sa.Column("labour_rate_id", sa.Integer(), nullable=False),
        sa.Column("machine_hourly", sa.Integer(), nullable=False),
        sa.Column("labour_hourly", sa.Integer(), nullable=False),
        sa.Column("tending_load", sa.Float(), nullable=False),
        sa.Column("persons", sa.Float(), nullable=False),
        sa.Column("setup_minutes", sa.Float(), nullable=False),
        sa.Column("attended_minutes", sa.Float(), nullable=False),
        sa.Column("unattended_minutes", sa.Float(), nullable=False),
        sa.Column("split_estimated", sa.Boolean(), nullable=False),
        sa.Column("machine_setup", sa.Integer(), nullable=False),
        sa.Column("machine_attended", sa.Integer(), nullable=False),
        sa.Column("machine_unattended", sa.Integer(), nullable=False),
        sa.Column("labour_setup", sa.Integer(), nullable=False),
        sa.Column("labour_attended", sa.Integer(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created", sa.DateTime(timezone=True), nullable=False),
        sa.Column("superseded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("public_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["production_order_id"],
            ["production_order_table.id"],
            name="fk_production_order_cost_order_id",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["sample_id"],
            ["learned_estimate_sample_table.id"],
            name="fk_production_order_cost_sample_id",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["project_table.id"],
            name="fk_production_order_cost_project_id",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["made_item_id"],
            ["made_item_table.id"],
            name="fk_production_order_cost_made_item_id",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["machine_id"],
            ["production_machine_table.id"],
            name="fk_production_order_cost_machine_id",
        ),
        sa.ForeignKeyConstraint(
            ["machine_rate_id"],
            ["cost_rate_table.id"],
            name="fk_production_order_cost_machine_rate_id",
        ),
        sa.ForeignKeyConstraint(
            ["labour_rate_id"],
            ["cost_rate_table.id"],
            name="fk_production_order_cost_labour_rate_id",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    for column in (
        "production_order_id",
        "sample_id",
        "project_id",
        "made_item_id",
        "machine_id",
        "machine_rate_id",
        "labour_rate_id",
    ):
        op.create_index(f"ix_{_COSTS}_{column}", _COSTS, [column], unique=False)
    op.create_index(f"ix_{_COSTS}_public_id", _COSTS, ["public_id"], unique=True)
    op.create_index(
        "uq_production_order_cost_active",
        _COSTS,
        ["production_order_id"],
        unique=True,
        postgresql_where=sa.text("superseded_at IS NULL"),
        sqlite_where=sa.text("superseded_at IS NULL"),
    )


def _create_engineering_time() -> None:
    if _has_table(_ENGINEERING):
        return
    op.create_table(
        _ENGINEERING,
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created", sa.DateTime(timezone=True), nullable=False),
        sa.Column("changed", sa.DateTime(timezone=True), nullable=True),
        sa.Column("changes", sa.JSON(), nullable=False),
        sa.Column("made_item_id", sa.Integer(), nullable=False),
        sa.Column("person_id", sa.Integer(), nullable=False),
        sa.Column("worked_on", sa.Date(), nullable=False),
        sa.Column("minutes", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(), nullable=False),
        sa.Column("note", sa.String(), nullable=True),
        sa.Column("rate_id", sa.Integer(), nullable=True),
        sa.Column("hourly", sa.Integer(), nullable=True),
        sa.Column("amount", sa.Integer(), nullable=True),
        sa.Column("creator_id", sa.Integer(), nullable=False),
        sa.Column("changed_by_id", sa.Integer(), nullable=True),
        sa.Column("public_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["made_item_id"], ["made_item_table.id"], name="fk_engineering_time_made_item_id"
        ),
        sa.ForeignKeyConstraint(
            ["person_id"], ["user_table.id"], name="fk_engineering_time_person_id"
        ),
        sa.ForeignKeyConstraint(
            ["rate_id"], ["cost_rate_table.id"], name="fk_engineering_time_rate_id"
        ),
        sa.ForeignKeyConstraint(
            ["creator_id"], ["user_table.id"], name="fk_engineering_time_creator_id"
        ),
        sa.ForeignKeyConstraint(
            ["changed_by_id"], ["user_table.id"], name="fk_engineering_time_table_changed_by_id"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    for column in ("made_item_id", "person_id", "rate_id", "creator_id", "changed_by_id"):
        op.create_index(f"ix_{_ENGINEERING}_{column}", _ENGINEERING, [column], unique=False)
    op.create_index(f"ix_{_ENGINEERING}_public_id", _ENGINEERING, ["public_id"], unique=True)


def upgrade() -> None:
    _rewrite_permissions("user_table", _granted, people_only=True)
    _rewrite_permissions("user_group_table", _granted)
    _create_rates()
    _create_order_costs()
    _create_engineering_time()


def downgrade() -> None:
    for table in _PERMISSION_TABLES:
        _rewrite_permissions(table, _revoked)
    # Costs and engineering time refer to the rates, so they go first.
    for table in (_ENGINEERING, _COSTS, _TABLE):
        if _has_table(table):
            op.drop_table(table)
