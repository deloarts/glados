"""
The setup of the `ark_backup` role on a real Postgres: containers that start
together must all get through it.

Roles belong to the whole server, so the test drops the role again and
refuses to run on a server that already has it.
"""

from __future__ import annotations

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import create_engine
from sqlalchemy import text

from src.bootstrap.cli.ark import ROLE
from src.bootstrap.cli.ark import ensure_role

STARTS = 16


@pytest.fixture
def server_url(_postgres: str) -> Iterator[str]:
    engine = create_engine(_postgres, isolation_level="AUTOCOMMIT")
    exists = text("SELECT 1 FROM pg_roles WHERE rolname = :name")
    with engine.connect() as connection:
        if connection.execute(exists, {"name": ROLE}).scalar_one_or_none():
            pytest.fail(f"the server already has the role {ROLE}; use a throwaway server")
    try:
        yield _postgres
    finally:
        with engine.connect() as connection:
            connection.execute(text(f"DROP ROLE IF EXISTS {ROLE}"))
        engine.dispose()


def test_containers_starting_together_all_set_up_the_role(server_url: str) -> None:
    together = Barrier(STARTS)

    def start() -> None:
        together.wait(timeout=30)
        ensure_role(server_url, "p" * 32)

    with ThreadPoolExecutor(STARTS) as pool:
        starts = [pool.submit(start) for _ in range(STARTS)]
    assert [start.exception() for start in starts] == [None] * STARTS

    engine = create_engine(server_url)
    with engine.connect() as connection:
        reads_all = connection.execute(
            text("SELECT pg_has_role(:name, 'pg_read_all_data', 'MEMBER')"), {"name": ROLE}
        ).scalar_one()
    engine.dispose()
    assert reads_all is True
