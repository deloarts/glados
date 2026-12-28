"""
What Glados keeps about Ark in the backup_state table, one row per concern:
`backup_sources` holds the generation of the source list and the
fingerprint it was sent for, `backup_alerts` the alert record, and
`backup_config` the copy of Ark's settings with the restore it was last
sent to Ark after. No route returns these rows,
and the fingerprint is keyed, so the stored value reveals no secret.
"""

from collections.abc import AsyncIterator
from collections.abc import Callable
from collections.abc import Mapping
from contextlib import asynccontextmanager
from dataclasses import asdict
from dataclasses import fields
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.ext.asyncio import async_sessionmaker

from src.modules.platform.adapters.outbound.persistence.models.backup_state_model import (
    BackupStateOrmModel,
)
from src.modules.platform.domain.entities.ark import BackupConfig
from src.modules.platform.domain.entities.ark import MirroredConfig
from src.modules.platform.domain.services.backup_alerts import AlertBox
from src.modules.platform.domain.services.backup_alerts import AlertRecord
from src.modules.platform.domain.services.backup_alerts import moment_of
from src.shared_kernel.domain.services.clock import now_utc

BACKUP_SOURCES_SECTION = "backup_sources"
BACKUP_ALERTS_SECTION = "backup_alerts"
BACKUP_CONFIG_SECTION = "backup_config"


async def _locked_row(db: AsyncSession, section: str) -> BackupStateOrmModel | None:
    row: BackupStateOrmModel | None = await db.scalar(
        select(BackupStateOrmModel)
        .where(BackupStateOrmModel.section == section)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return row


def _write(
    db: AsyncSession, row: BackupStateOrmModel | None, section: str, data: dict[str, Any]
) -> None:
    if row is None:
        db.add(BackupStateOrmModel(section=section, data=data, changed=now_utc()))
    else:
        row.data = data
        row.changed = now_utc()


def _generation(stored: Mapping[str, Any]) -> int:
    value = stored.get("generation")
    return value if isinstance(value, int) and value >= 0 else 0


class SqlAlchemySourceGeneration:
    """The `ISourceGeneration` port on the `backup_sources` row. Each call
    runs in a transaction of its own and locks the row."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def bump_if_changed(self, fingerprint: str) -> int:
        def bump(stored: Mapping[str, Any]) -> tuple[int, str]:
            generation = _generation(stored)
            if stored.get("fingerprint") == fingerprint and generation > 0:
                return generation, fingerprint
            return generation + 1, fingerprint

        return await self._update(bump)

    async def raise_to(self, generation: int, fingerprint: str) -> int:
        return await self._update(
            lambda stored: (max(_generation(stored), generation), fingerprint)
        )

    async def _update(self, change: Callable[[Mapping[str, Any]], tuple[int, str]]) -> int:
        for attempt in range(2):
            async with self._sessions() as db:
                row = await _locked_row(db, BACKUP_SOURCES_SECTION)
                stored: Mapping[str, Any] = {} if row is None else dict(row.data)
                generation, fingerprint = change(stored)
                data = {"generation": generation, "fingerprint": fingerprint}
                if stored != data:
                    _write(db, row, BACKUP_SOURCES_SECTION, data)
                try:
                    await db.commit()
                except IntegrityError:
                    # Another process stored the first row in the same moment.
                    if attempt:
                        raise
                    continue
                return generation
        raise AssertionError("unreachable")


def _isoformat(moment: datetime | None) -> str | None:
    return None if moment is None else moment.isoformat()


def _alert_record(stored: Mapping[str, Any]) -> AlertRecord:
    raw_codes = stored.get("codes")
    codes = {
        str(code): at
        for code, value in (raw_codes.items() if isinstance(raw_codes, Mapping) else [])
        if (at := moment_of(value)) is not None
    }
    return AlertRecord(
        codes=codes,
        last_mail=moment_of(stored.get("last_mail")),
        last_check=moment_of(stored.get("last_check")),
        last_success=moment_of(stored.get("last_success")),
        last_failure=moment_of(stored.get("last_failure")),
    )


async def read_alert_record(db: AsyncSession) -> AlertRecord:
    """The record of the last hourly check, without locking it; empty before
    the first one."""
    row = await db.get(BackupStateOrmModel, BACKUP_ALERTS_SECTION)
    return _alert_record({} if row is None else dict(row.data))


class SqlAlchemyAlertLog:
    """The `IAlertLog` port on the `backup_alerts` row."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    @asynccontextmanager
    async def locked(self) -> AsyncIterator[AlertBox]:
        async with self._sessions() as db:
            row = await _locked_row(db, BACKUP_ALERTS_SECTION)
            box = AlertBox(_alert_record({} if row is None else dict(row.data)))
            yield box
            _write(
                db,
                row,
                BACKUP_ALERTS_SECTION,
                {
                    "codes": {code: at.isoformat() for code, at in box.record.codes.items()},
                    "last_mail": _isoformat(box.record.last_mail),
                    "last_check": _isoformat(box.record.last_check),
                    "last_success": _isoformat(box.record.last_success),
                    "last_failure": _isoformat(box.record.last_failure),
                },
            )
            try:
                await db.commit()
            except IntegrityError:
                # Another process stored the first record; it alerts this time.
                await db.rollback()


RESTORE_SEEN_KEY = "restore_seen"


def config_of(stored: Mapping[str, Any]) -> BackupConfig:
    """The stored copy, with Ark's defaults for whatever is missing."""
    known = {
        f.name: value
        for f in fields(BackupConfig)
        if isinstance(value := stored.get(f.name), int) and not isinstance(value, bool)
    }
    return BackupConfig(**known)


class SqlAlchemyBackupConfigMirror:
    """The `IBackupConfigMirror` port in the caller's transaction."""

    def __init__(self, session: AsyncSession) -> None:
        self._db = session

    async def save(self, config: BackupConfig) -> None:
        row = await self._db.get(BackupStateOrmModel, BACKUP_CONFIG_SECTION)
        data: dict[str, Any] = asdict(config)
        if row is not None and isinstance(seen := row.data.get(RESTORE_SEEN_KEY), str):
            data[RESTORE_SEEN_KEY] = seen
        await self._store(row, data)

    async def stored(self) -> MirroredConfig | None:
        row = await self._db.get(BackupStateOrmModel, BACKUP_CONFIG_SECTION)
        if row is None:
            return None
        seen = row.data.get(RESTORE_SEEN_KEY)
        return MirroredConfig(config_of(dict(row.data)), seen if isinstance(seen, str) else None)

    async def mark_restore(self, restore: str) -> None:
        row = await self._db.get(BackupStateOrmModel, BACKUP_CONFIG_SECTION)
        if row is None:
            return
        await self._store(row, {**dict(row.data), RESTORE_SEEN_KEY: restore})

    async def _store(self, row: BackupStateOrmModel | None, data: dict[str, Any]) -> None:
        if row is not None and dict(row.data) == data:
            return
        _write(self._db, row, BACKUP_CONFIG_SECTION, data)
        await self._db.flush()


class StandaloneBackupConfigMirror:
    """The `IBackupConfigMirror` port for the background loop, which commits
    the copy in a transaction of its own."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def save(self, config: BackupConfig) -> None:
        async with self._sessions() as db:
            await SqlAlchemyBackupConfigMirror(db).save(config)
            await self._commit(db)

    async def stored(self) -> MirroredConfig | None:
        async with self._sessions() as db:
            return await SqlAlchemyBackupConfigMirror(db).stored()

    async def mark_restore(self, restore: str) -> None:
        async with self._sessions() as db:
            await SqlAlchemyBackupConfigMirror(db).mark_restore(restore)
            await self._commit(db)

    @staticmethod
    async def _commit(db: AsyncSession) -> None:
        try:
            await db.commit()
        except IntegrityError:
            # Another process stored the same copy in the same moment.
            await db.rollback()
