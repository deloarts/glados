"""
The `IAlertNotifier` port on the alert mail that failed scheduled tasks use:
one mail per alert recipient of the mail settings.
"""

from collections.abc import Collection

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.ext.asyncio import async_sessionmaker

from src.modules.platform.adapters.outbound.external.mail.smtp_mail_service import SmtpMailService
from src.modules.platform.adapters.outbound.persistence.repositories.platform_settings_repository import (
    SqlAlchemyPlatformSettingsRepository,
)
from src.modules.platform.domain.entities.ark import Problem
from src.modules.platform.domain.services.backup_alerts import AlertNotSentError
from src.modules.platform.infrastructure.logging.logger import log

TASK_NAME = "backup"


def alert_details(problems: list[Problem], new: Collection[str]) -> str:
    """The problems as lines of the mail, the new ones marked."""
    return "\n".join(
        f"{'[new] ' if problem.code in new else ''}{problem.code}: {problem.message}"
        for problem in problems
    )


class MailAlertNotifier:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def notify(self, problems: list[Problem], new: Collection[str]) -> None:
        # Mail switched off or no recipient sends nothing.
        try:
            async with self._sessions() as db:
                settings = SqlAlchemyPlatformSettingsRepository(db)
                mail = SmtpMailService(await settings.get_mail(), settings_repo=settings)
                sent = await mail.send_schedule_error(TASK_NAME, alert_details(problems, new))
        except Exception as exc:
            log.exception("Could not mail the backup problems.")
            raise AlertNotSentError from exc
        if not sent:
            raise AlertNotSentError
