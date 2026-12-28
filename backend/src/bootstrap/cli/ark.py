"""
The container entrypoint's duties towards Ark, the backup sidecar.

Run as `python -m src.bootstrap.cli.ark prepare [--dev]` before the
migrations and `python -m src.bootstrap.cli.ark sources` after them.

`prepare` does, in this order:

1. Opens the database after a restore. Ark leaves a restored database closed
   until the app starts again, so the app cannot keep serving what it cached
   from the old data. It is opened only when Ark reports that a restore waits
   for the app. A database that is closed for any other reason stays closed.
2. Ensures the `ark_backup` role Ark dumps with: created when missing, its
   password set from ARK_DB_PASSWORD as a SCRAM verifier computed here, so the
   plaintext never reaches the Postgres log, and granted `pg_read_all_data`.
   Roles are not part of a dump, so a restore into a new cluster needs this on
   every start.
3. Asks Ark for a pre-migration dump when migrations are pending and the
   database holds tables, and waits for it. A database that a newer image has
   migrated gets no dump and stops the start, since this image cannot run on it
   and a dump of it could push out the one needed to go back.

Without ARK_URL only development may migrate a database that holds data.
Elsewhere `prepare` refuses, because there would be no dump to go back to.
GLADOS_SKIP_PRE_MIGRATION_DUMP=true lets an operator who took a backup by
other means migrate anyway, on every start while it is set.

`sources` tells Ark where the files are, configures a new Ark and copies its
settings into the database. A failure is logged and ignored, since the backend
does the same every hour.

Exit code 0 means go on, 1 that the entrypoint must stop.
"""

import argparse
import asyncio
import base64
import hashlib
import hmac
import os
import re
import secrets
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy import text
from sqlalchemy.engine import URL
from sqlalchemy.engine import make_url
from sqlalchemy.pool import NullPool

from src.modules.platform.adapters.outbound.external.ark.ark_http import HttpArkClient
from src.modules.platform.adapters.outbound.persistence.advisory_lock import AdvisoryLockKey
from src.modules.platform.domain.entities.ark import ArkError
from src.modules.platform.domain.entities.ark import ArkStatus
from src.modules.platform.infrastructure.config.boot_guard import assert_ark_env_ok
from src.modules.platform.infrastructure.config.settings import ArkSettings
from src.modules.platform.infrastructure.config.settings import Settings
from src.modules.platform.ports.outbound.ark_client_port import IArkClient

_BACKEND_ROOT = Path(__file__).resolve().parents[3]
ROLE = "ark_backup"
SKIP_VARIABLE = "GLADOS_SKIP_PRE_MIGRATION_DUMP"
AWAITING_APP_START = "awaiting_app_start"
# How long Ark may take to answer after the stack started it.
STATUS_WAIT_SECONDS = 60.0
STATUS_RETRY_SECONDS = 2.0
SCRAM_ITERATIONS = 4096
_REVISION = re.compile(r"[A-Za-z0-9_.-]{1,64}")
_VERIFIER = re.compile(r"SCRAM-SHA-256\$[0-9]+:[A-Za-z0-9+/=]+\$[A-Za-z0-9+/=]+:[A-Za-z0-9+/=]+")


@dataclass(frozen=True, slots=True)
class SchemaState:
    """The revisions the database is at, the heads the image brings, whether
    the database holds any table at all, and which of its revisions the image
    has no migration for."""

    current: frozenset[str]
    heads: frozenset[str]
    has_tables: bool
    unknown: frozenset[str] = frozenset()

    @property
    def pending(self) -> bool:
        return self.current != self.heads

    @property
    def needs_dump(self) -> bool:
        return self.pending and (bool(self.current) or self.has_tables)

    @property
    def revision(self) -> str:
        return "-".join(sorted(self.current)) or "none"


def say(message: str) -> None:
    print(message, flush=True)


def complain(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def is_postgres(db_url: str) -> bool:
    return make_url(db_url).get_backend_name() == "postgresql"


def sync_url(db_url: str) -> URL:
    """The URL with a synchronous driver, so the checks run without an event
    loop."""
    return make_url(db_url).set(drivername="postgresql+psycopg")


def maintenance_url(db_url: str) -> URL:
    """The same server and owner, on the `postgres` database, which stays
    open while the app's database is closed."""
    return sync_url(db_url).set(database="postgres")


def database_name(db_url: str) -> str:
    return make_url(db_url).database or "postgres"


def quote_identifier(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def scram_verifier(password: str, *, salt: bytes | None = None) -> str:
    """The SCRAM-SHA-256 verifier Postgres stores for `password`.

    Postgres accepts it in place of a plaintext password and keeps it as it
    is. Postgres normalises passwords with SASLprep first, which changes only
    passwords with unusual Unicode characters; the generated passwords Ark's
    README asks for are plain ASCII.
    """
    salt = salt if salt is not None else secrets.token_bytes(16)
    salted = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, SCRAM_ITERATIONS)
    client_key = hmac.new(salted, b"Client Key", hashlib.sha256).digest()
    stored_key = hashlib.sha256(client_key).digest()
    server_key = hmac.new(salted, b"Server Key", hashlib.sha256).digest()

    def b64(data: bytes) -> str:
        return base64.b64encode(data).decode()

    return f"SCRAM-SHA-256${SCRAM_ITERATIONS}:{b64(salt)}${b64(stored_key)}:{b64(server_key)}"


def database_open(db_url: str) -> bool:
    """Whether the app's database accepts connections, read from
    `pg_database`."""
    engine = create_engine(maintenance_url(db_url), poolclass=NullPool)
    try:
        with engine.connect() as connection:
            allowed = connection.execute(
                text("SELECT datallowconn FROM pg_database WHERE datname = :name"),
                {"name": database_name(db_url)},
            ).scalar_one_or_none()
    finally:
        engine.dispose()
    # A database that does not exist yet is created by Postgres' own start,
    # never closed by Ark; the migrations then report it.
    return allowed is None or bool(allowed)


def open_database(db_url: str) -> None:
    engine = create_engine(
        maintenance_url(db_url), poolclass=NullPool, isolation_level="AUTOCOMMIT"
    )
    try:
        with engine.connect() as connection:
            connection.execute(
                text(
                    f"ALTER DATABASE {quote_identifier(database_name(db_url))} "
                    "WITH ALLOW_CONNECTIONS true"
                )
            )
    finally:
        engine.dispose()


def password_statement(verifier: str) -> str:
    return f"ALTER ROLE {ROLE} WITH LOGIN PASSWORD '{verifier}'"


def ensure_role(db_url: str, password: str) -> None:
    """Creates `ark_backup` when missing, sets its password and grants it
    read access.

    Postgres fails one of two sessions that change the same role at once, so
    an advisory lock lets one container do it at a time. The session holds the
    lock, and NullPool closes the session with the connection, which releases it.
    """
    verifier = scram_verifier(password)
    # ALTER ROLE takes no bind parameters; the verifier holds only base64
    # characters, digits and separators, never a quote or a percent sign. It
    # goes to the driver as it is, since text() would read its ":<key>" as a
    # bind parameter.
    if not _VERIFIER.fullmatch(verifier):
        raise ValueError("unexpected SCRAM verifier")
    engine = create_engine(sync_url(db_url), poolclass=NullPool, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as connection:
            connection.execute(
                text("SELECT pg_advisory_lock(:key)"), {"key": int(AdvisoryLockKey.ARK_ROLE)}
            )
            exists = connection.execute(
                text("SELECT 1 FROM pg_roles WHERE rolname = :name"), {"name": ROLE}
            ).scalar_one_or_none()
            if exists is None:
                connection.execute(text(f"CREATE ROLE {ROLE} LOGIN"))
            connection.exec_driver_sql(password_statement(verifier))
            connection.execute(text(f"GRANT pg_read_all_data TO {ROLE}"))
    finally:
        engine.dispose()


def schema_state(db_url: str) -> SchemaState:
    """Reads the database's alembic revision and the image's script heads."""
    from sqlalchemy import inspect

    from alembic.config import Config
    from alembic.runtime.migration import MigrationContext
    from alembic.script import ScriptDirectory

    config = Config(str(_BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(_BACKEND_ROOT / "alembic"))
    scripts = ScriptDirectory.from_config(config)
    heads = frozenset(scripts.get_heads())
    known = {script.revision for script in scripts.walk_revisions()}

    engine = create_engine(sync_url(db_url), poolclass=NullPool)
    try:
        with engine.connect() as connection:
            current = frozenset(MigrationContext.configure(connection).get_current_heads())
            has_tables = bool(inspect(connection).get_table_names())
    finally:
        engine.dispose()
    return SchemaState(current=current, heads=heads, has_tables=has_tables, unknown=current - known)


async def wait_for_status(
    client: IArkClient,
    *,
    wait: float = STATUS_WAIT_SECONDS,
    retry: float = STATUS_RETRY_SECONDS,
    clock: Callable[[], float] = time.monotonic,
) -> ArkStatus | ArkError:
    """Ark's status, waiting up to `wait` seconds for Ark to answer at all.

    Only an unreachable Ark is asked again; any other refusal (a wrong token)
    is final and returned as it is.
    """
    deadline = clock() + wait
    while True:
        try:
            return await client.status()
        except ArkError as exc:
            if exc.code != "unreachable" or clock() >= deadline:
                return exc
        await asyncio.sleep(retry)


def skip_requested() -> bool:
    return os.environ.get(SKIP_VARIABLE, "").strip().lower() == "true"


def open_after_restore(db_url: str, status: ArkStatus | ArkError | None) -> bool:
    """Opens the database when a restore waits for the app. False when it cannot
    be reached or stays closed."""
    try:
        is_open = database_open(db_url)
    except Exception as exc:
        complain(f"ERROR: cannot reach Postgres: {exc}")
        return False
    if not is_open:
        if isinstance(status, ArkStatus):
            restore = status.last_restore
            if restore is not None and restore.state == AWAITING_APP_START:
                say(
                    f"Ark: the restore of {restore.backup or 'a backup'} waits for the app. "
                    "Opening the database."
                )
                open_database(db_url)
            else:
                complain(
                    "ERROR: the database refuses connections and Ark does not report a "
                    "restore that waits for the app. A failed file restore keeps it closed "
                    "on purpose; see the log of Ark's restore service."
                )
                return False
        else:
            complain(
                "ERROR: the database refuses connections. A restore may be waiting for the "
                "app: start Ark first, then restart the backend."
            )
            return False
    return True


def set_up_role(db_url: str, ark: ArkSettings) -> bool:
    """Ensures the role Ark dumps with. False when that failed."""
    if not (ark.enabled and ark.db_password):
        return True
    try:
        ensure_role(db_url, ark.db_password)
    except Exception as exc:
        complain(f"ERROR: cannot set up the database role {ROLE}: {exc}")
        return False
    say(f"Ark: the database role {ROLE} is in place.")
    return True


def dump_before_migrating(
    ark: ArkSettings, state: SchemaState, status: ArkStatus | ArkError | None, *, dev: bool
) -> bool:
    """Has Ark dump a database that is about to be migrated. False when the
    migration must not run."""
    if skip_requested():
        complain(f"{SKIP_VARIABLE}=true: migrating without a pre-migration dump.")
        return True
    if not ark.enabled:
        if dev:
            say("Ark: ARK_URL is not set (development), migrating without a dump.")
            return True
        complain(
            "ERROR: migrations are pending but ARK_URL is not set, so no pre-migration dump "
            f"can be taken and nothing was migrated. Run Ark, or set {SKIP_VARIABLE}=true "
            "after taking a backup by other means."
        )
        return False
    if isinstance(status, ArkError):
        complain(
            "ERROR: migrations are pending but Ark does not answer, so nothing was migrated. "
            f"Start Ark, or set {SKIP_VARIABLE}=true after taking a backup by other means."
        )
        return False
    if not _REVISION.fullmatch(state.revision):
        complain(f"ERROR: the database revision {state.revision!r} is not one Ark accepts.")
        return False

    say(
        f"Ark: the database is at {state.revision}, the image brings "
        f"{', '.join(sorted(state.heads))}. Asking Ark for a pre-migration dump."
    )
    client = HttpArkClient(ark.url, ark.token or "")
    try:
        run = asyncio.run(client.pre_migration(state.revision))
    except ArkError as exc:
        complain(
            f"ERROR: the pre-migration dump failed ({exc.code}): {exc.message}. Nothing was "
            f"migrated. Fix the cause, or set {SKIP_VARIABLE}=true to migrate without it."
        )
        return False
    if run.state != "succeeded":
        complain(f"ERROR: the pre-migration dump ended as {run.state}. Nothing was migrated.")
        return False
    say(f"Ark: pre-migration dump {run.id} taken.")
    return True


def prepare(settings: Settings, *, dev: bool) -> int:
    db_url = settings.database.url
    if not is_postgres(db_url):
        say("Ark: not a Postgres database, nothing to prepare.")
        return 0
    ark = settings.ark
    try:
        # Checked before the role gets its password, since the backend's own
        # boot guard runs only after the migrations.
        assert_ark_env_ok(ark, debug=dev)
    except RuntimeError as exc:
        complain(f"ERROR: {exc}")
        return 1

    status: ArkStatus | ArkError | None = None
    if ark.enabled:
        client = HttpArkClient(ark.url, ark.token or "")
        status = asyncio.run(wait_for_status(client))
        if isinstance(status, ArkError):
            complain(f"Ark does not answer ({status.code}): {status.message}")

    if not (open_after_restore(db_url, status) and set_up_role(db_url, ark)):
        return 1

    try:
        state = schema_state(db_url)
    except Exception as exc:
        complain(f"ERROR: cannot read the schema revision: {exc}")
        return 1
    if state.unknown:
        complain(
            f"ERROR: the database is at {state.revision}, which this image does not know. A "
            "newer version has migrated it. Run that version, or restore the pre-migration "
            "dump to go back."
        )
        return 1
    if not state.pending:
        say("Ark: no pending migration, no pre-migration dump needed.")
        return 0
    if not state.needs_dump:
        say("Ark: empty database, nothing to dump before migrating.")
        return 0
    return 0 if dump_before_migrating(ark, state, status, dev=dev) else 1


async def send_sources(settings: Settings) -> None:
    """Sends the list of places the files are in, configures a new Ark and
    copies its settings into the database. Never raises."""
    # Loads every ORM model, without which SQLAlchemy cannot map the few used here.
    import src.modules.platform.adapters.outbound.persistence.alembic_imports  # noqa: F401
    from src.modules.platform.adapters.outbound.external.ark.factory import create_ark_client
    from src.modules.platform.adapters.outbound.external.ark.factory import (
        create_hourly_backup_work,
    )
    from src.modules.platform.adapters.outbound.external.ark.factory import create_source_sync
    from src.modules.platform.adapters.outbound.persistence.session import engine

    if not settings.ark.enabled:
        return
    try:
        ark = create_ark_client()
        if ark is None:
            return
        checks = await create_source_sync(ark).send()
        for check in checks:
            if check.reachable is False:
                complain(f"Ark cannot read the source {check.id}: {check.error}")
        say(f"Ark: sent {len(checks)} source(s).")
        await create_hourly_backup_work(ark).sync_config()
    except ArkError as exc:
        complain(f"Ark: the sources were not sent ({exc.code}): {exc.message}")
    except Exception as exc:
        complain(f"Ark: the sources were not sent: {exc}")
    finally:
        await engine.dispose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m src.bootstrap.cli.ark")
    commands = parser.add_subparsers(dest="command", required=True)
    prepare_parser = commands.add_parser("prepare", help="before the migrations")
    prepare_parser.add_argument(
        "--dev", action="store_true", help="development: migrate without Ark"
    )
    commands.add_parser("sources", help="after the migrations")
    args = parser.parse_args(argv)
    from src.modules.platform.infrastructure.config.settings import cfg

    settings = cfg
    if args.command == "prepare":
        return prepare(settings, dev=args.dev)
    asyncio.run(send_sources(settings))
    return 0


if __name__ == "__main__":
    sys.exit(main())
