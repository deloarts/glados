"""
Runs the real Alembic machinery against a throwaway, file-based SQLite
database created fresh under tmp_path, never a configured one, to catch
drift that the create_all-based schema in tests/integration/conftest.py
cannot see, since that path never touches a migration file at all.

The history starts at a single initial migration whose only Postgres-only
part, the pg_trgm extension and its GIN indexes, is skipped on other
dialects, so the whole chain applies to SQLite. Any later migration that
breaks this, typically a bare op.alter_column() outside
`op.batch_alter_table(...)`, fails here. The "does autogenerate see any
drift" check runs against a real Postgres, the dialect production applies
migrations against, see test_migrations_postgres.py (opt-in via
GLADOS_TEST_PG_URL).

SQLite also proves the revision graph has exactly one head (no accidental
branch), that every migration file defines both upgrade() and downgrade(),
and that the initial migration refuses to be rolled back, since dropping
the whole schema is never a downgrade.
"""

import importlib
import json
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import Engine
from sqlalchemy import create_engine
from sqlalchemy import inspect
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from src.modules.platform.adapters.outbound.persistence.alembic_imports import model_module_names
from src.modules.platform.adapters.outbound.persistence.models.base import Base
from src.modules.platform.infrastructure.config.settings import cfg

_REPO_ROOT = Path(__file__).resolve().parents[2]


def _alembic_config() -> Config:
    config = Config(str(_REPO_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(_REPO_ROOT / "alembic"))
    return config


def test_migration_history_has_exactly_one_head() -> None:
    """A second head means a forgotten down_revision, alembic upgrade head
    would silently stop applying the branch nobody merged."""
    script = ScriptDirectory.from_config(_alembic_config())
    heads = script.get_heads()
    assert len(heads) == 1, f"expected exactly one head, found {heads!r}"


def test_every_migration_defines_upgrade_and_downgrade() -> None:
    script = ScriptDirectory.from_config(_alembic_config())
    missing = [
        rev.revision
        for rev in script.walk_revisions()
        if not (
            callable(getattr(rev.module, "upgrade", None))
            and callable(getattr(rev.module, "downgrade", None))
        )
    ]
    assert missing == []


def test_alembic_upgrade_head_creates_every_model_table_on_sqlite(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Applies every migration to a throwaway file under tmp_path, never a
    configured database, and checks that the result has exactly the tables
    the ORM models declare.

    alembic/env.py resolves its target URL from `cfg.database.url` (the
    process-wide Settings singleton) afresh on every invocation, not from
    anything set on the Config object built here, so redirecting it means
    monkeypatching that attribute for the duration of this test.
    """
    for name in model_module_names():
        importlib.import_module(name)
    db_path = tmp_path / "alembic_migration_test.db"
    monkeypatch.setattr(cfg.database, "url", f"sqlite:///{db_path}")

    command.upgrade(_alembic_config(), "head")
    engine = create_engine(f"sqlite:///{db_path}")
    try:
        with engine.connect() as connection:
            tables = set(inspect(connection).get_table_names())
        assert tables == set(Base.metadata.tables) | {"alembic_version"}
    finally:
        engine.dispose()


def test_the_initial_migration_cannot_be_rolled_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_path = tmp_path / "alembic_downgrade_test.db"
    monkeypatch.setattr(cfg.database, "url", f"sqlite:///{db_path}")
    config = _alembic_config()
    script = ScriptDirectory.from_config(config)
    initial = next(rev for rev in script.walk_revisions() if rev.down_revision is None)

    command.upgrade(config, initial.revision)
    with pytest.raises(NotImplementedError):
        command.downgrade(config, "base")


def test_the_booking_details_migration_round_trips_on_sqlite(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The partial unique index lets a superseded assessment sit next to the
    order's active one, and the downgrade deletes the superseded row, rounds
    the decimal minutes and drops the new columns, so the upgrade applies
    again afterwards."""
    db_path = tmp_path / "alembic_booking_details_test.db"
    monkeypatch.setattr(cfg.database, "url", f"sqlite:///{db_path}")
    config = _alembic_config()
    command.upgrade(config, "1d9522656391")
    engine = create_engine(f"sqlite:///{db_path}")
    insert = text(
        "INSERT INTO manufacturing_assessment_table (id, created, production_order_id, "
        "operator_id, actual_minutes_per_piece, complexity, public_id, superseded_at) "
        "VALUES (:id, '2026-03-02 08:00:00', 1, 1, :minutes, 'normal', :public_id, :superseded)"
    )
    try:
        with engine.begin() as connection:
            connection.execute(
                insert,
                {"id": 1, "minutes": 4.5, "public_id": uuid4().hex, "superseded": "2026-03-02"},
            )
            connection.execute(
                insert, {"id": 2, "minutes": 6.75, "public_id": uuid4().hex, "superseded": None}
            )
        with pytest.raises(IntegrityError), engine.begin() as connection:
            connection.execute(
                insert, {"id": 3, "minutes": 7.0, "public_id": uuid4().hex, "superseded": None}
            )

        engine.dispose()
        command.downgrade(config, "4788f43a8638")
        with engine.connect() as connection:
            rows = connection.execute(
                text("SELECT id, actual_minutes_per_piece FROM manufacturing_assessment_table")
            ).all()
            columns = {
                table: {c["name"] for c in inspect(connection).get_columns(table)}
                for table in (
                    "manufacturing_assessment_table",
                    "production_order_interruption_table",
                    "production_order_table",
                )
            }
        assert [(row_id, minutes) for row_id, minutes in rows] == [(2, 7)]
        assert "superseded_at" not in columns["manufacturing_assessment_table"]
        assert (
            not {"resumed_operator_id", "ended_by", "pause_cause"}
            & columns["production_order_interruption_table"]
        )
        assert "first_started_operator_id" not in columns["production_order_table"]

        engine.dispose()
        command.upgrade(config, "head")
    finally:
        engine.dispose()


def test_the_unique_login_names_migration_round_trips_on_sqlite(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Accounts that differ only in case get free names, the system account
    keeps its own even when a twin is older, blank VAT IDs become NULL, and the
    indexes refuse a new twin. The downgrade takes the indexes away again and a
    second upgrade changes nothing more."""
    db_path = tmp_path / "alembic_login_names_test.db"
    monkeypatch.setattr(cfg.database, "url", f"sqlite:///{db_path}")
    config = _alembic_config()
    command.upgrade(config, "7c1f0a94be35")
    engine = create_engine(f"sqlite:///{db_path}")
    insert_user = text(
        "INSERT INTO user_table (id, created, username, full_name, email, hashed_password, "
        "is_active, is_systemuser, public_id) VALUES (:id, '2026-03-02 08:00:00', :username, "
        "'Someone', :email, 'x', 1, :system, :public_id)"
    )
    accounts = [
        (1, "SYSTEM", "a@example.com", False),
        (2, "system", "system@example.com", True),
        (3, "alice", "Alice@example.com", False),
        (4, "Alice", "alice@example.com", False),
        (5, "alice-DUP4", "alice+dup4@example.com", False),
        (6, "bob", "no address", False),
        (7, "carol", "No Address", False),
    ]
    insert_supplier = text(
        "INSERT INTO supplier_table (id, created, changed, changes, archived, name, level, "
        "vat_id, creator_id, public_id) VALUES (:id, '2026-03-02 08:00:00', '2026-03-02 08:00:00', '[]', "
        "0, 'Steel', 'B', :vat_id, 2, :public_id)"
    )

    def _names() -> dict[int, tuple[str, str]]:
        with engine.connect() as connection:
            rows = connection.execute(text("SELECT id, username, email FROM user_table")).all()
        return {row.id: (row.username, row.email) for row in rows}

    try:
        with engine.begin() as connection:
            for user_id, username, email, system in accounts:
                connection.execute(
                    insert_user,
                    {
                        "id": user_id,
                        "username": username,
                        "email": email,
                        "system": system,
                        "public_id": uuid4().hex,
                    },
                )
            for supplier_id, vat_id in ((1, "  "), (2, " ATU1 ")):
                connection.execute(
                    insert_supplier,
                    {"id": supplier_id, "vat_id": vat_id, "public_id": uuid4().hex},
                )
        engine.dispose()
        command.upgrade(config, "head")

        expected = {
            1: ("SYSTEM-dup1", "a@example.com"),
            2: ("system", "system@example.com"),
            3: ("alice", "Alice@example.com"),
            4: ("Alice-dup4-2", "alice+dup4-2@example.com"),
            5: ("alice-DUP4", "alice+dup4@example.com"),
            6: ("bob", "no address"),
            7: ("carol", "No Address+dup7"),
        }
        assert _names() == expected
        with engine.connect() as connection:
            vat_ids = connection.execute(text("SELECT vat_id FROM supplier_table ORDER BY id"))
            assert list(vat_ids.scalars()) == [None, " ATU1 "]
        twin = {
            "id": 8,
            "username": "ALICE",
            "email": "new@example.com",
            "system": False,
            "public_id": uuid4().hex,
        }
        with pytest.raises(IntegrityError), engine.begin() as connection:
            connection.execute(insert_user, twin)

        engine.dispose()
        command.downgrade(config, "7c1f0a94be35")
        assert _names() == expected
        with engine.begin() as connection:
            connection.execute(insert_user, twin)
            connection.execute(text("DELETE FROM user_table WHERE id = 8"))

        engine.dispose()
        command.upgrade(config, "head")
        assert _names() == expected
    finally:
        engine.dispose()


def _demand_indexes(engine: Engine) -> set[str]:
    with engine.connect() as connection:
        names = connection.execute(
            text(
                "SELECT name FROM sqlite_master WHERE type = 'index' AND name LIKE 'uq_source_item_demand_lot%'"
            )
        )
        return set(names.scalars())


def test_a_lot_can_have_an_ended_demand_beside_the_live_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The index on the demands of a lot leaves out a demand ended with what
    arrived. The downgrade puts the old index back, or keeps the new one when
    a lot has two demands by then, and a second upgrade works from either."""
    db_path = tmp_path / "alembic_lot_demands_test.db"
    monkeypatch.setattr(cfg.database, "url", f"sqlite:///{db_path}")
    config = _alembic_config()
    before, old, new = (
        "7c1f0a94be35",
        "uq_source_item_demand_lot_id_active",
        "uq_source_item_demand_lot_id_live",
    )
    command.upgrade(config, "head")
    engine = create_engine(f"sqlite:///{db_path}")
    insert = text(
        "INSERT INTO source_item_demand_item_table (created, changes, status, quantity, unit, "
        "items_per_unit, high_priority, notify_on_delivery, creator_id, lot_id, project_id, "
        "public_id, fulfilled_manually_at) VALUES ('2026-03-02 08:00:00', '[]', 'open', 1, "
        "'pcs', 1, 0, 0, 1, 1, 1, :public_id, :ended)"
    )

    def add(ended: str | None) -> None:
        with engine.begin() as connection:
            connection.execute(insert, {"public_id": uuid4().hex, "ended": ended})

    try:
        assert _demand_indexes(engine) == {new}
        add("2026-03-02 09:00:00")
        engine.dispose()
        command.downgrade(config, before)
        assert _demand_indexes(engine) == {old}
        with pytest.raises(IntegrityError):
            add(None)

        engine.dispose()
        command.upgrade(config, "head")
        assert _demand_indexes(engine) == {new}
        add(None)
        with pytest.raises(IntegrityError):
            add(None)

        engine.dispose()
        command.downgrade(config, before)
        assert _demand_indexes(engine) == {new}
        engine.dispose()
        command.upgrade(config, "head")
        assert _demand_indexes(engine) == {new}
    finally:
        engine.dispose()


def test_the_cost_permissions_reach_who_worked_with_prices(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """People who write orders get both cost permissions, those with projects
    may read costs, and service accounts and everyone else stay as they are.
    The downgrade takes the permissions back."""
    db_path = tmp_path / "alembic_cost_permissions_test.db"
    monkeypatch.setattr(cfg.database, "url", f"sqlite:///{db_path}")
    config = _alembic_config()
    command.upgrade(config, "7f71691cc254")
    engine = create_engine(f"sqlite:///{db_path}")
    held = {
        "buyer": ["write:orders", "write:projects"],
        "writer": ["write:projects"],
        "manager": ["manage:projects"],
        "floor": ["write:production_orders"],
        "key": ["write:orders"],
    }

    def _permissions() -> dict[str, list[str]]:
        with engine.connect() as connection:
            rows = connection.execute(text("SELECT username, permissions FROM user_table")).all()
        return {row.username: json.loads(row.permissions) for row in rows}

    try:
        with engine.begin() as connection:
            for number, (name, permissions) in enumerate(held.items(), start=1):
                connection.execute(
                    text(
                        "INSERT INTO user_table (id, created, username, full_name, email, "
                        "hashed_password, is_active, is_service_account, permissions, public_id) "
                        "VALUES (:id, '2026-03-02 08:00:00', :name, 'Someone', :email, 'x', 1, "
                        ":service, :permissions, :public_id)"
                    ),
                    {
                        "id": number,
                        "name": name,
                        "email": f"{name}@example.com",
                        "service": name == "key",
                        "permissions": json.dumps(permissions),
                        "public_id": uuid4().hex,
                    },
                )
        engine.dispose()
        command.upgrade(config, "b41d7c60e9a2")
        assert _permissions() == {
            "buyer": ["write:orders", "write:projects", "read:costs", "write:costs"],
            "writer": ["write:projects", "read:costs"],
            "manager": ["manage:projects", "read:costs"],
            "floor": ["write:production_orders"],
            "key": ["write:orders"],
        }

        engine.dispose()
        command.downgrade(config, "7f71691cc254")
        assert _permissions() == held
    finally:
        engine.dispose()
