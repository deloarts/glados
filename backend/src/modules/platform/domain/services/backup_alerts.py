"""
When to mail the alert recipients about a backup problem.

Ark sends no mail itself, so Glados alerts when a problem of severity
`error` appears, and reminds once a day while any persists.
"""

from collections.abc import Mapping
from collections.abc import Sequence
from dataclasses import dataclass
from dataclasses import field
from dataclasses import replace
from datetime import datetime
from datetime import timedelta

from src.modules.platform.domain.entities.ark import ArkRunTrigger
from src.modules.platform.domain.entities.ark import ArkStatus
from src.modules.platform.domain.entities.ark import Problem

REMIND_AFTER = timedelta(days=1)
# The hourly check runs in one process only: another one that comes within
# this gap of the last check skips its turn.
CHECK_GAP = timedelta(minutes=50)

# Stands for Ark itself not answering, which hides every other problem.
UNREACHABLE = "ark_unreachable"


class AlertNotSentError(Exception):
    """A due mail reached none of the alert recipients."""


@dataclass(frozen=True, slots=True)
class AlertRecord:
    """The error codes already reported, each with when it was first seen, the last
    mail and the last hourly check of any process. The readiness probe and the
    metrics read it too, so neither has to call Ark."""

    codes: Mapping[str, datetime] = field(default_factory=dict)
    last_mail: datetime | None = None
    last_check: datetime | None = None
    # When the newest good backup and the newest failed backup run finished, as
    # of the last check that reached Ark.
    last_success: datetime | None = None
    last_failure: datetime | None = None


@dataclass(slots=True)
class AlertBox:
    """Holds the record while it is locked; whatever it holds at the end is stored."""

    record: AlertRecord


@dataclass(frozen=True, slots=True)
class AlertDecision:
    record: AlertRecord
    # The problems to report, empty when no mail is due.
    report: list[Problem]
    # The codes that appeared since the last check.
    new: frozenset[str]


def mail_failed(record: AlertRecord) -> AlertRecord:
    """The record after a due mail reached nobody, so the next check mails
    again. The codes stay, since the readiness probe reports them."""
    return replace(record, last_mail=None)


def claim_check(record: AlertRecord, now: datetime) -> AlertRecord | None:
    """The record with this check noted, or None when another process checked just now."""
    if record.last_check is not None and now - record.last_check < CHECK_GAP:
        return None
    return replace(record, last_check=now)


def moment_of(value: object) -> datetime | None:
    """The time in an ISO 8601 text, None for anything else."""
    try:
        return datetime.fromisoformat(value) if isinstance(value, str) else None
    except ValueError:
        return None


def note_runs(record: AlertRecord, status: ArkStatus) -> AlertRecord:
    """The record with the times of the newest good and the newest failed
    backup. A time stays when Ark no longer names one, for example after its
    state was lost. Restore tests and verifications are no backups."""
    last_success = moment_of(status.last_success) or record.last_success
    last_failure = record.last_failure
    run = status.last_run
    if (
        run is not None
        and run.state == "failed"
        and run.trigger not in (ArkRunTrigger.RESTORE_TEST, ArkRunTrigger.VERIFY)
    ):
        last_failure = moment_of(run.finished) or last_failure
    return replace(record, last_success=last_success, last_failure=last_failure)


def decide(record: AlertRecord, problems: Sequence[Problem], now: datetime) -> AlertDecision:
    """Mails when an error appeared, or once a day while errors persist; forgets solved ones."""
    errors = {problem.code: problem for problem in problems if problem.is_error}
    new = frozenset(errors) - frozenset(record.codes)
    codes = {code: record.codes.get(code, now) for code in errors}
    reminder_due = record.last_mail is None or now - record.last_mail >= REMIND_AFTER
    due = bool(errors) and (bool(new) or reminder_due)
    return AlertDecision(
        record=replace(record, codes=codes, last_mail=now if due else record.last_mail),
        report=list(errors.values()) if due else [],
        new=new,
    )
