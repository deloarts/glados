"""The entrypoint's duties towards Ark: when it opens the database, sets up
the role and asks for a pre-migration dump, and when it refuses to go on.

No test talks to a database: the steps that would are replaced, and a fake
stands in for Ark.
"""

import base64
import hashlib
import hmac
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import create_engine
from sqlalchemy import text

from src.bootstrap.cli import ark as cli
from src.modules.platform.adapters.outbound.external.ark import factory
from src.modules.platform.domain.entities.ark import ArkError
from src.modules.platform.domain.entities.ark import LastRestore
from src.modules.platform.infrastructure.config.settings import DatabaseSettings
from src.modules.platform.infrastructure.config.settings import Settings
from src.modules.platform.infrastructure.config.settings import cfg
from tests.ark_fake import FakeArk

PG = "postgresql+psycopg://glados:secret@postgres:5432/glados"


def state(current: set[str], heads: set[str], *, has_tables: bool) -> cli.SchemaState:
    return cli.SchemaState(
        current=frozenset(current), heads=frozenset(heads), has_tables=has_tables
    )


def test_the_schema_decision() -> None:
    assert not state({"0008"}, {"0008"}, has_tables=True).needs_dump
    assert state({"0007"}, {"0008"}, has_tables=True).needs_dump
    # A fresh database has nothing to lose.
    fresh = state(set(), {"0008"}, has_tables=False)
    assert fresh.pending
    assert not fresh.needs_dump
    # Tables without an alembic revision are still data worth keeping.
    assert state(set(), {"0008"}, has_tables=True).needs_dump
    assert state(set(), {"0008"}, has_tables=True).revision == "none"
    assert state({"b", "a"}, {"c"}, has_tables=True).revision == "a-b"


def test_urls() -> None:
    assert cli.is_postgres(PG)
    assert not cli.is_postgres("sqlite:///./glados.sqlite3")
    assert cli.sync_url("postgresql+asyncpg://u@db/x").drivername == "postgresql+psycopg"
    assert cli.maintenance_url(PG).database == "postgres"
    assert cli.database_name(PG) == "glados"
    assert cli.quote_identifier('we"ird') == '"we""ird"'


def test_the_scram_verifier_matches_rfc_7677() -> None:
    """The verifier answers the RFC's example exchange as a server would."""
    salt = base64.b64decode("W22ZaJ0SNY7soEsUEjb6gQ==")
    verifier = cli.scram_verifier("pencil", salt=salt)
    head, keys = verifier.split("$", 1)[1].split("$")
    assert head == "4096:W22ZaJ0SNY7soEsUEjb6gQ=="
    stored_key, server_key = (base64.b64decode(part) for part in keys.split(":"))
    nonce = "rOprNGfwEbeRWgbNEkqO%hvYDpWUa2RaTCAfuxFIlj)hNlF$k0"
    auth_message = (
        f"n=user,r=rOprNGfwEbeRWgbNEkqO,r={nonce},s=W22ZaJ0SNY7soEsUEjb6gQ==,i=4096,"
        f"c=biws,r={nonce}"
    ).encode()
    server_signature = hmac.new(server_key, auth_message, hashlib.sha256).digest()
    assert base64.b64encode(server_signature).decode() == (
        "6rriTRBi23WpRR/wtup+mMhUZUn/dB5nLTJRsjl95G4="
    )
    proof = base64.b64decode("dHzbZapWIk4jUhN+Ute9ytag9zjfMHgsqmmiz7AndVQ=")
    client_signature = hmac.new(stored_key, auth_message, hashlib.sha256).digest()
    client_key = bytes(a ^ b for a, b in zip(proof, client_signature, strict=True))
    assert hashlib.sha256(client_key).digest() == stored_key
    # A fresh salt every time, and nothing a SQL literal could trip over.
    assert cli.scram_verifier("pencil") != cli.scram_verifier("pencil")
    assert "'" not in cli.scram_verifier("it's")


class Steps:
    """Stands in for every step that would touch Postgres, and records what ran."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, ark: FakeArk) -> None:
        self.ran: list[str] = []
        self.open = True
        self.schema = state({"0007"}, {"0008"}, has_tables=True)
        monkeypatch.setattr(cli, "database_open", lambda url: self.open)
        monkeypatch.setattr(cli, "open_database", lambda url: self.ran.append("open"))
        monkeypatch.setattr(
            cli, "ensure_role", lambda url, password: self.ran.append(f"role:{password}")
        )
        monkeypatch.setattr(cli, "schema_state", lambda url: self.schema)
        monkeypatch.setattr(cli, "HttpArkClient", lambda url, token: ark)
        real_wait = cli.wait_for_status

        async def no_wait(client: Any) -> Any:
            return await real_wait(client, wait=0, retry=0)

        monkeypatch.setattr(cli, "wait_for_status", no_wait)


@pytest.fixture
def ark() -> FakeArk:
    return FakeArk()


@pytest.fixture
def steps(monkeypatch: pytest.MonkeyPatch, ark: FakeArk) -> Steps:
    monkeypatch.delenv(cli.SKIP_VARIABLE, raising=False)
    return Steps(monkeypatch, ark)


def settings(*, ark: bool = True, url: str = PG) -> Settings:
    extra: dict[str, Any] = (
        {"ark_url": "http://ark:8080", "ark_token": "t" * 32, "ark_db_password": "pw"}
        if ark
        else {}
    )
    return cfg.model_copy(update={"database": DatabaseSettings(url=url), **extra})


def test_sqlite_needs_nothing(steps: Steps) -> None:
    assert cli.prepare(settings(url="sqlite:///x.db"), dev=False) == 0
    assert steps.ran == []


def test_pending_migrations_get_a_dump_after_the_role(steps: Steps, ark: FakeArk) -> None:
    assert cli.prepare(settings(), dev=False) == 0
    assert steps.ran == ["role:pw"]
    assert ark.revisions == ["0007"]


def test_an_image_older_than_the_database_stops_without_a_dump(
    steps: Steps, ark: FakeArk, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A dump of the newer database could push out the one needed to go back."""
    steps.schema = cli.SchemaState(
        current=frozenset({"0009"}),
        heads=frozenset({"0008"}),
        has_tables=True,
        unknown=frozenset({"0009"}),
    )
    assert cli.prepare(settings(), dev=False) == 1
    monkeypatch.setenv(cli.SKIP_VARIABLE, "true")
    assert cli.prepare(settings(), dev=False) == 1
    assert ark.revisions == []


def test_the_schema_state_names_revisions_the_image_does_not_have(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cli, "sync_url", lambda url: url)
    url = f"sqlite:///{tmp_path / 'schema.db'}"
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32))"))
        connection.execute(text("INSERT INTO alembic_version VALUES ('from_the_future')"))
    assert cli.schema_state(url).unknown == {"from_the_future"}
    head = next(iter(cli.schema_state(url).heads))
    with engine.begin() as connection:
        connection.execute(text("UPDATE alembic_version SET version_num = :head"), {"head": head})
    engine.dispose()
    assert cli.schema_state(url).unknown == frozenset()
    assert not cli.schema_state(url).pending


def test_nothing_pending_needs_no_dump(steps: Steps, ark: FakeArk) -> None:
    steps.schema = state({"0008"}, {"0008"}, has_tables=True)
    assert cli.prepare(settings(), dev=False) == 0
    assert steps.ran == ["role:pw"]
    assert ark.revisions == []


def test_a_failed_dump_stops_the_start(
    steps: Steps, ark: FakeArk, monkeypatch: pytest.MonkeyPatch
) -> None:
    ark.fail("pre_migration", "dump_failed")
    assert cli.prepare(settings(), dev=False) == 1
    ark.fail("pre_migration", "dump_failed")
    monkeypatch.setenv(cli.SKIP_VARIABLE, "true")
    assert cli.prepare(settings(), dev=False) == 0


def test_any_other_skip_value_still_takes_the_dump(
    steps: Steps, ark: FakeArk, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(cli.SKIP_VARIABLE, "yes")
    assert cli.prepare(settings(), dev=False) == 0
    assert ark.revisions == ["0007"]


def test_an_unreachable_ark_stops_only_a_pending_migration(steps: Steps, ark: FakeArk) -> None:
    ark.fail("status", "unreachable", times=10)
    assert cli.prepare(settings(), dev=False) == 1
    steps.schema = state({"0008"}, {"0008"}, has_tables=True)
    assert cli.prepare(settings(), dev=False) == 0


def test_a_restored_database_is_opened_only_when_ark_waits_for_the_app(
    steps: Steps, ark: FakeArk
) -> None:
    steps.open = False
    ark.fail("status", "unreachable", times=10)
    assert cli.prepare(settings(), dev=False) == 1
    assert "open" not in steps.ran

    ark.errors.clear()
    ark.last_restore = LastRestore(
        backup="b1", state="failed", started=None, finished=None, error_message="x"
    )
    assert cli.prepare(settings(), dev=False) == 1
    assert "open" not in steps.ran

    ark.last_restore = LastRestore(
        backup="b1", state="awaiting_app_start", started=None, finished=None, error_message=None
    )
    assert cli.prepare(settings(), dev=False) == 0
    assert steps.ran[0] == "open"


def test_without_ark_only_development_migrates_data(
    steps: Steps, monkeypatch: pytest.MonkeyPatch
) -> None:
    plain = settings(ark=False)
    assert cli.prepare(plain, dev=False) == 1
    assert cli.prepare(plain, dev=True) == 0
    steps.schema = state(set(), {"0008"}, has_tables=False)
    assert cli.prepare(plain, dev=False) == 0
    steps.schema = state({"0007"}, {"0008"}, has_tables=True)
    monkeypatch.setenv(cli.SKIP_VARIABLE, "true")
    assert cli.prepare(plain, dev=False) == 0
    assert steps.ran == []


def test_ark_without_its_password_is_refused(steps: Steps) -> None:
    broken = settings().model_copy(update={"ark_db_password": None})
    assert cli.prepare(broken, dev=False) == 1


class _Connection:
    def __init__(self, ran: list[str]) -> None:
        self.ran = ran

    def __enter__(self) -> "_Connection":
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def execute(self, statement: Any, parameters: Any = None) -> Any:
        self.ran.append(f"execute:{statement}")

        class Result:
            def scalar_one_or_none(self) -> None:
                return None

        return Result()

    def exec_driver_sql(self, statement: str) -> None:
        self.ran.append(f"driver:{statement}")


def test_the_password_reaches_the_driver_untouched(monkeypatch: pytest.MonkeyPatch) -> None:
    """The verifier holds ":<base64>", which SQLAlchemy's text() would take for a parameter."""
    ran: list[str] = []

    class Engine:
        def connect(self) -> "_Connection":
            return _Connection(ran)

        def dispose(self) -> None:
            return None

    monkeypatch.setattr(cli, "create_engine", lambda *args, **kwargs: Engine())
    cli.ensure_role(PG, "pw")
    driver = [line for line in ran if line.startswith("driver:")]
    assert len(driver) == 1
    assert driver[0].startswith(
        "driver:ALTER ROLE ark_backup WITH LOGIN PASSWORD 'SCRAM-SHA-256$4096:"
    )
    assert any("CREATE ROLE ark_backup LOGIN" in line for line in ran)
    assert any("GRANT pg_read_all_data TO ark_backup" in line for line in ran)


def test_the_example_env_holds_the_refused_sample_for_every_ark_secret() -> None:
    example = Path(__file__).parents[3] / ".env.example"
    if not example.is_file():
        # The arm64 job runs the tests inside the backend image, which holds
        # only the backend; the amd64 job runs on the whole checkout.
        pytest.skip(".env.example lies outside the backend and is not mounted here")
    values = dict(
        line.split("=", 1)
        for line in example.read_text().splitlines()
        if line and not line.startswith("#") and "=" in line
    )
    assert {values[key] for key in ("ARK_TOKEN", "ARK_SECRET_KEY", "ARK_DB_PASSWORD")} == {
        "change_me"
    }


def test_prepare_refuses_a_sample_role_password_outside_development(steps: Steps) -> None:
    sample = settings().model_copy(update={"ark_db_password": "change_me"})
    assert cli.prepare(sample, dev=False) == 1
    assert steps.ran == []
    assert cli.prepare(sample, dev=True) == 0


async def test_sources_never_stops_the_start(
    monkeypatch: pytest.MonkeyPatch, ark: FakeArk, capsys: pytest.CaptureFixture[str]
) -> None:
    class Refusing:
        async def send(self) -> None:
            raise ArkError("unauthorized", "wrong token", 401)

    monkeypatch.setattr(factory, "create_ark_client", lambda: ark)
    monkeypatch.setattr(factory, "create_source_sync", lambda client: Refusing())
    await cli.send_sources(settings())
    assert "unauthorized" in capsys.readouterr().err


def test_the_sources_command_loads_every_model() -> None:
    """The entrypoint runs it in a process of its own, where nothing else has
    loaded the models the mappers refer to."""
    code = (
        "import asyncio\n"
        "from src.bootstrap.cli import ark as cli\n"
        "from src.modules.platform.infrastructure.config.settings import cfg\n"
        "update = {'ark_url': 'http://127.0.0.1:9', 'ark_token': 't' * 32}\n"
        "asyncio.run(cli.send_sources(cfg.model_copy(update=update)))\n"
        "from sqlalchemy.orm import configure_mappers\n"
        "configure_mappers()\n"
    )
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
