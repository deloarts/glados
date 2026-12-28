"""
The migration lock in alembic/env.py on a real Postgres: a second migration
waits while another process holds the lock.

The test works in its own scratch database on the server GLADOS_TEST_PG_URL
names, created and dropped here, so the shared throwaway database of the race
tests is never migrated.
"""

from __future__ import annotations

import threading
import time
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy import text
from sqlalchemy.engine import make_url

from alembic import command
from alembic.config import Config as AlembicConfig
from alembic.script import ScriptDirectory
from src.modules.platform.adapters.outbound.persistence.advisory_lock import AdvisoryLockKey

_BACKEND_ROOT = Path(__file__).resolve().parents[2]


def _alembic_config() -> AlembicConfig:
    config = AlembicConfig(str(_BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(_BACKEND_ROOT / "alembic"))
    return config


def _head() -> str:
    head = ScriptDirectory.from_config(_alembic_config()).get_current_head()
    assert head is not None
    return head


@pytest.fixture
def scratch_url(_postgres: str) -> Iterator[str]:
    """A scratch database with the schema from the models and the head
    revision stamped, as a deployed database has. Dropped afterwards."""
    from src.modules.platform.adapters.outbound.persistence.models.base import Base
    from tests.pg.conftest import _import_all_models

    name = f"glados_lock_{uuid.uuid4().hex[:8]}"
    admin = create_engine(
        make_url(_postgres).set(database="postgres"), isolation_level="AUTOCOMMIT"
    )
    with admin.connect() as connection:
        connection.execute(text(f'CREATE DATABASE "{name}"'))
    url = make_url(_postgres).set(database=name).render_as_string(hide_password=False)
    try:
        engine = create_engine(url)
        _import_all_models()
        Base.metadata.create_all(engine)
        with engine.begin() as connection:
            connection.execute(
                text("CREATE TABLE alembic_version (version_num VARCHAR(32) PRIMARY KEY)")
            )
            connection.execute(text("INSERT INTO alembic_version VALUES (:v)"), {"v": _head()})
        engine.dispose()
        yield url
    finally:
        with admin.connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()


class TestMigrationLock:
    def test_a_second_migration_waits_for_the_lock(self, scratch_url):
        key = int(AdvisoryLockKey.MIGRATION)
        engine = create_engine(scratch_url)
        holder = engine.connect()
        holder.begin()
        holder.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": key})
        failures: list[BaseException] = []

        def migrate() -> None:
            try:
                with engine.connect() as connection:
                    config = _alembic_config()
                    config.attributes["connection"] = connection
                    command.upgrade(config, "head")
                    connection.commit()
            except BaseException as exc:
                failures.append(exc)

        worker = threading.Thread(target=migrate)
        worker.start()
        try:
            deadline = time.monotonic() + 10
            waiting = 0
            while time.monotonic() < deadline and not waiting:
                with engine.connect() as watcher:
                    waiting = watcher.execute(
                        text(
                            "SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' "
                            "AND NOT granted AND objid = :key"
                        ),
                        {"key": key},
                    ).scalar_one()
                time.sleep(0.05)
            assert waiting == 1
            assert worker.is_alive()
        finally:
            holder.rollback()
            holder.close()
            worker.join(timeout=30)
            engine.dispose()

        assert not worker.is_alive()
        assert failures == []
