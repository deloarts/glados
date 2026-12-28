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

from src.modules.platform.domain.entities.ark import Problem

REMIND_AFTER = timedelta(days=1)
# The hourly check runs in one process only: another one that comes within
# this gap of the last check skips its turn.
CHECK_GAP = timedelta(minutes=50)

# Stands for Ark itself not answering, which hides every other problem.
UNREACHABLE = "ark_unreachable"


@dataclass(frozen=True, slots=True)
class AlertRecord:
    """The error codes already reported, each with when it was first seen, the last
    mail and the last hourly check of any process."""

    codes: Mapping[str, datetime] = field(default_factory=dict)
    last_mail: datetime | None = None
    last_check: datetime | None = None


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


def claim_check(record: AlertRecord, now: datetime) -> AlertRecord | None:
    """The record with this check noted, or None when another process checked just now."""
    if record.last_check is not None and now - record.last_check < CHECK_GAP:
        return None
    return replace(record, last_check=now)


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
