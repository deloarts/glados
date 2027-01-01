"""
A crew: a team of people with leads. Membership is the qualification for
the crew's fabrication and inspection methods, so a step draws people's
minutes from the crews of its method, whether it runs on a machine or not.
Leads keep their crews' members, default shifts and absences up to date.
"""

from dataclasses import dataclass
from dataclasses import field
from datetime import datetime

from src.shared_kernel.domain.entities.base import Entity


@dataclass(frozen=True)
class CrewMember:
    user_id: int
    is_lead: bool = False
    # Denormalized, filled by the repository mapper. A deactivated person
    # stays a member without any capacity, so reactivating them restores it.
    full_name: str = ""
    is_active: bool = True


@dataclass
class Crew(Entity):
    # ── Server-managed ────────────────────────────────────────────────
    created: datetime
    changed: datetime | None
    changes: list[str]
    archived: bool

    # ── Core fields ───────────────────────────────────────────────────
    name: str
    note: str | None
    members: list[CrewMember] = field(default_factory=list)
    fabrication_method_ids: list[int] = field(default_factory=list)
    inspection_method_ids: list[int] = field(default_factory=list)

    # ── Audit ─────────────────────────────────────────────────────────
    creator_id: int = 0
    creator_full_name: str = ""
    changed_by_id: int | None = None
    changed_by_full_name: str | None = None

    # Position in the hand-kept order of the crews (shared_kernel list_order).
    sort_order: int = 0

    @property
    def member_ids(self) -> list[int]:
        return [m.user_id for m in self.members]

    @property
    def lead_ids(self) -> list[int]:
        return [m.user_id for m in self.members if m.is_lead]
