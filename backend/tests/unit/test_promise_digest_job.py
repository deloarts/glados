"""
Unit test of the promise digest job in main.py: the mail service gets the
session's unit of work, so the read transaction ends before each mail. Every
class the job builds is replaced, so no database is touched.
"""

from contextlib import asynccontextmanager

import src.bootstrap.main as main_module


class FakeSettingsRepo:
    def __init__(self, db: object) -> None:
        self.db = db

    async def get_mail(self) -> None:
        return None


class FakeDigest:
    async def execute(self) -> int:
        return 0


async def test_the_digest_job_gives_the_mail_service_its_unit_of_work(monkeypatch):
    @asynccontextmanager
    async def lock(*_args: object):
        yield True

    built: list[object] = []

    def mail_service(_mail: object, settings_repo: object = None, uow: object = None) -> object:
        built.append(uow)
        return object()

    monkeypatch.setattr(main_module, "advisory_lock", lock)
    monkeypatch.setattr(main_module, "SqlAlchemyAdminSettingsRepository", FakeSettingsRepo)
    monkeypatch.setattr(main_module, "SqlAlchemyUnitOfWork", lambda db: ("uow", db))
    monkeypatch.setattr(main_module, "SmtpMailService", mail_service)
    sessions: list[object] = []

    def digest(db: object, _mail: object, _replay_guard: object) -> FakeDigest:
        sessions.append(db)
        return FakeDigest()

    monkeypatch.setattr(main_module, "build_send_promise_digest", digest)

    await main_module._send_promise_digest()

    assert built == [("uow", sessions[0])]
