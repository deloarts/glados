"""Mails the alert recipients when Ark reports a problem, since Ark sends no mail itself."""

from collections.abc import Callable
from datetime import datetime

from src.modules.platform.domain.entities.ark import ArkError
from src.modules.platform.domain.entities.ark import ArkStatus
from src.modules.platform.domain.entities.ark import Problem
from src.modules.platform.domain.services.backup_alerts import UNREACHABLE
from src.modules.platform.domain.services.backup_alerts import AlertNotSentError
from src.modules.platform.domain.services.backup_alerts import claim_check
from src.modules.platform.domain.services.backup_alerts import decide
from src.modules.platform.domain.services.backup_alerts import mail_failed
from src.modules.platform.domain.services.backup_alerts import note_runs
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.ark_client_port import IArkClient
from src.modules.platform.ports.outbound.backup_sources_port import IAlertLog
from src.modules.platform.ports.outbound.backup_sources_port import IAlertNotifier


class BackupAlerts:
    def __init__(
        self,
        ark: IArkClient,
        log: IAlertLog,
        notifier: IAlertNotifier,
        clock: Callable[[], datetime],
    ) -> None:
        self._ark = ark
        self._log = log
        self._notifier = notifier
        self._clock = clock

    async def claim(self) -> bool:
        """Whether this process does the hourly work now; at most one of them does each hour."""
        async with self._log.locked() as box:
            claimed = claim_check(box.record, self._clock())
            if claimed is None:
                return False
            box.record = claimed
        return True

    async def check(self) -> bool:
        """Reads Ark's problems and mails when one appeared or a day passed; returns whether it did.

        The locked record lets only one process mail, even when several check.
        A mail that reached nobody is due again at the next check.
        """
        status: ArkStatus | None = None
        try:
            status = await self._ark.status()
            problems = status.problems
        except ArkError as exc:
            log.warning("Ark does not answer the alert check: %s", exc.code)
            problems = [
                Problem(
                    code=UNREACHABLE,
                    severity="error",
                    message="The backup service does not answer.",
                )
            ]
        async with self._log.locked() as box:
            record = box.record if status is None else note_runs(box.record, status)
            decision = decide(record, problems, self._clock())
            box.record = decision.record
        if not decision.report:
            return False
        try:
            await self._notifier.notify(decision.report, decision.new)
        except AlertNotSentError:
            log.warning("The mail about the backup problems reached nobody; the next check retries")
            async with self._log.locked() as box:
                box.record = mail_failed(box.record)
            return False
        return True
