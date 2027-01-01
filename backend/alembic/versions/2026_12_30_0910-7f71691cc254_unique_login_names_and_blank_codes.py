"""unique login names, blank codes and demands of a lot

Revision ID: 7f71691cc254
Revises: 7c1f0a94be35
Create Date: 2026-12-30 09:10:00.000000

Two rules the code relied on and the database did not hold, and one the
database held too strictly.

Sign-in ignores upper and lower case, but usernames and e-mail addresses were
unique only as written, so `Alice` could take over the login of `alice`. Two
unique indexes on lower() end that. Accounts that already collide are renamed
first: the system account, or else the oldest account, keeps its name, which is
the one that could sign in by it, and every other one gets a `dup` suffix with
its id. The ids of the renamed accounts are written to the log, and an
administrator should give them a proper name.

A blank GTIN or VAT ID counts as a value for the unique indexes on live rows, so
a second item or company without one was refused. Blank values become NULL.

A lot could have one raw material demand that is not canceled. A source switch
after part of the material arrived ends the old demand with what arrived and
demands the rest, so the insert was refused. The index now leaves out a demand
that was ended by hand or by such a switch.

Downgrade drops the two indexes on the names and puts the old index on the
demands back. Where a lot already has two demands the old index cannot hold them,
so the new one stays and the log says so; the old code works with it too. The new
names stay, since they are valid under the old schema too, and a NULL is not
turned back into a blank.
"""

import logging
from collections.abc import Callable
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "7f71691cc254"
down_revision: str | None = "7c1f0a94be35"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

log = logging.getLogger("alembic.runtime.migration")

_USER = "user_table"
_NAME_INDEXES = {"username": "uq_user_username_ci", "email": "uq_user_email_ci"}
_BLANK_CODES = (
    ("bought_item_table", "gtin"),
    ("supplier_table", "vat_id"),
    ("customer_table", "vat_id"),
)
_DEMAND = "source_item_demand_item_table"
_OLD_DEMAND_INDEX = "uq_source_item_demand_lot_id_active"
_LIVE_DEMAND_INDEX = "uq_source_item_demand_lot_id_live"
_NOT_CANCELED = "canceled_at IS NULL"
_LIVE = f"{_NOT_CANCELED} AND fulfilled_manually_at IS NULL"


def _columns(table: str) -> set[str]:
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table(table):
        return set()
    return {c["name"] for c in inspector.get_columns(table)}


def _has_index(name: str) -> bool:
    """Looked up by name in the catalogue, because the inspector of some
    versions leaves out indexes on expressions."""
    bind = op.get_bind()
    catalogue = (
        "SELECT 1 FROM pg_indexes WHERE schemaname = current_schema() AND indexname = :name"
        if bind.dialect.name == "postgresql"
        else "SELECT 1 FROM sqlite_master WHERE type = 'index' AND name = :name"
    )
    return bind.execute(sa.text(catalogue), {"name": name}).first() is not None


def _one_demand_per_lot(name: str, where: str) -> None:
    op.create_index(
        name,
        _DEMAND,
        ["lot_id"],
        unique=True,
        postgresql_where=sa.text(where),
        sqlite_where=sa.text(where),
    )


def _demands_have_columns() -> bool:
    return {"lot_id", "canceled_at", "fulfilled_manually_at"} <= _columns(_DEMAND)


def _suffixed_username(value: str, suffix: str) -> str:
    return f"{value}-{suffix}"


def _suffixed_email(value: str, suffix: str) -> str:
    """Plus addressing, so mail still reaches the same mailbox on servers that
    know it. A value without an @ gets the suffix at its end."""
    local, at, domain = value.rpartition("@")
    return f"{local}+{suffix}@{domain}" if at else f"{value}+{suffix}"


def _rename_twins(column: str, suffixed: Callable[[str, str], str]) -> None:
    """Gives every account but the first of each group a name nobody has. The
    comparison uses the database's own lower(), the one the index uses."""
    bind = op.get_bind()
    users = sa.table(
        _USER,
        sa.column("id", sa.Integer),
        sa.column("is_systemuser", sa.Boolean),
        sa.column(column, sa.String),
    )
    value = users.c[column]
    rows = bind.execute(
        sa.select(users.c.id, value, sa.func.lower(value)).order_by(
            sa.case((users.c.is_systemuser.is_(True), 0), else_=1), users.c.id
        )
    ).all()
    taken = {key for _, _, key in rows}
    seen: set[str] = set()
    for user_id, current, key in rows:
        if key not in seen:
            seen.add(key)
            continue
        attempt = 1
        while True:
            suffix = f"dup{user_id}" if attempt == 1 else f"dup{user_id}-{attempt}"
            candidate = suffixed(current, suffix)
            candidate_key = bind.scalar(sa.select(sa.func.lower(candidate)))
            if candidate_key not in taken:
                break
            attempt += 1
        taken.add(candidate_key)
        bind.execute(sa.update(users).where(users.c.id == user_id).values({column: candidate}))
        log.warning(
            "User #%s had the same %s as another account except for upper and lower case. "
            "It got a new one with the suffix %r.",
            user_id,
            column,
            suffix,
        )


def upgrade() -> None:
    user_columns = _columns(_USER)
    if {"username", "email", "is_systemuser"} <= user_columns:
        _rename_twins("username", _suffixed_username)
        _rename_twins("email", _suffixed_email)
        for column, index in _NAME_INDEXES.items():
            if not _has_index(index):
                op.create_index(index, _USER, [sa.literal_column(f"lower({column})")], unique=True)

    for table, column in _BLANK_CODES:
        if column not in _columns(table):
            continue
        codes = sa.table(table, sa.column(column, sa.String))
        op.execute(
            sa.update(codes).where(sa.func.trim(codes.c[column]) == "").values({column: None})
        )

    if _demands_have_columns():
        if not _has_index(_LIVE_DEMAND_INDEX):
            _one_demand_per_lot(_LIVE_DEMAND_INDEX, _LIVE)
        if _has_index(_OLD_DEMAND_INDEX):
            op.drop_index(_OLD_DEMAND_INDEX, table_name=_DEMAND)


def downgrade() -> None:
    for index in _NAME_INDEXES.values():
        if _has_index(index):
            op.drop_index(index, table_name=_USER)

    if not _demands_have_columns() or not _has_index(_LIVE_DEMAND_INDEX):
        return
    demands = sa.table(_DEMAND, sa.column("lot_id", sa.Integer), sa.column("canceled_at"))
    twice = (
        op.get_bind()
        .execute(
            sa.select(demands.c.lot_id)
            .where(demands.c.canceled_at.is_(None))
            .group_by(demands.c.lot_id)
            .having(sa.func.count() > 1)
            .order_by(demands.c.lot_id)
        )
        .scalars()
        .all()
    )
    if twice:
        log.warning(
            "Kept %s, because lots %s have more than one demand.", _LIVE_DEMAND_INDEX, twice
        )
        return
    if not _has_index(_OLD_DEMAND_INDEX):
        _one_demand_per_lot(_OLD_DEMAND_INDEX, _NOT_CANCELED)
    op.drop_index(_LIVE_DEMAND_INDEX, table_name=_DEMAND)
