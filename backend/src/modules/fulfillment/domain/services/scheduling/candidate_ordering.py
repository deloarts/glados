"""Auto-Plan's due-date backward pass and the ordering of its candidates.

Auto-Plan takes its candidates in one fixed order (sort_candidates): urgency,
then the position's due date from the backward pass, then creation, with the
orders of each lot kept in chain order.
"""

from dataclasses import dataclass
from datetime import date
from datetime import datetime
from datetime import timedelta
from datetime import tzinfo

from src.shared_kernel.domain.services.clock import as_utc

# Converts estimated minutes into rough days for the backward pass only.
_MINUTES_PER_WORKDAY = 480


def position_lead_days(
    kind: str, total_estimated_minutes: int, default_external_lead_days: int
) -> int:
    if kind == "external":
        return default_external_lead_days
    return max(1, -(-total_estimated_minutes // _MINUTES_PER_WORKDAY))  # ceil division


def compute_position_due_dates(
    position_sequences: list[int],
    lead_days_by_sequence: dict[int, int],
    lot_target_date: date | None,
    wait_days_by_sequence: dict[int, int] | None = None,
) -> dict[int, date | None]:
    """Backward pass: a position is due when its pieces have to be ready,
    the lot's target for the last one and the start of its successor for
    every earlier one, less the days its pieces wait after it, since the
    wait follows its work. The position before it has to be ready when its
    work starts, its due day less its lead days. Without a target every
    position is None."""
    if lot_target_date is None:
        return dict.fromkeys(position_sequences)
    waits = wait_days_by_sequence or {}
    due: dict[int, date | None] = {}
    next_start = lot_target_date
    for sequence in sorted(position_sequences, reverse=True):
        position_due = next_start - timedelta(days=waits.get(sequence, 0))
        due[sequence] = position_due
        next_start = position_due - timedelta(days=lead_days_by_sequence.get(sequence, 0))
    return due


@dataclass(frozen=True)
class AutoPlanCandidate:
    """One QUEUED, unpinned ProductionOrder eligible for auto-planning."""

    order_id: int
    urgency_rank: int  # UrgencyClass as an int, higher = more urgent
    position_due_date: date | None
    created_order: int  # a stable tiebreaker (e.g. order id or creation timestamp ordinal)
    # The candidate's lot and its position's sequence there, so the orders of
    # one lot are placed in chain order (keep_chain_order).
    lot_id: int | None = None
    position_sequence: int = 0


def sort_candidates_by_priority(candidates: list[AutoPlanCandidate]) -> list[AutoPlanCandidate]:
    """Urgency first, then due date (missing dates last), then creation."""
    return sorted(
        candidates,
        key=lambda c: (
            -c.urgency_rank,
            c.position_due_date is None,
            c.position_due_date or date.max,
            c.created_order,
        ),
    )


def keep_chain_order(candidates: list[AutoPlanCandidate]) -> list[AutoPlanCandidate]:
    """The candidates with the orders of each lot in position order within
    the slots that lot holds. Auto-Plan appends to queues in candidate
    order, so a later step placed before its predecessor on one machine
    would wait on an order queued behind it, a cycle the walk cannot date.
    Every other candidate keeps its slot."""
    slots_by_lot: dict[int, list[int]] = {}
    for index, candidate in enumerate(candidates):
        if candidate.lot_id is not None:
            slots_by_lot.setdefault(candidate.lot_id, []).append(index)
    ordered = list(candidates)
    for slots in slots_by_lot.values():
        in_chain_order = sorted(slots, key=lambda i: (candidates[i].position_sequence, i))
        for slot, index in zip(slots, in_chain_order, strict=True):
            ordered[slot] = candidates[index]
    return ordered


def sort_candidates(candidates: list[AutoPlanCandidate]) -> list[AutoPlanCandidate]:
    """Auto-Plan's one fixed order: urgency, then due date, then creation,
    with each lot kept in chain order."""
    return keep_chain_order(sort_candidates_by_priority(candidates))


def production_order_touches_date(
    planned_start: datetime | None,
    planned_end: datetime | None,
    target_date: date,
    *,
    zone: tzinfo,
) -> bool:
    """True when the planned window overlaps target_date, a calendar day in
    `zone`. The stored UTC start and end are converted to `zone` before
    their days are taken, so a window from 23:30 to 00:30 local time touches
    both local days. A naive value is read as UTC. Auto-Plan passes the
    tenant's default timezone and the tenant-local today, to leave today's
    planned orders alone so a worker's queue does not change mid-day."""
    if planned_start is None or planned_end is None:
        return False
    start_day = as_utc(planned_start).astimezone(zone).date()
    end_day = as_utc(planned_end).astimezone(zone).date()
    return start_day <= target_date <= end_day
