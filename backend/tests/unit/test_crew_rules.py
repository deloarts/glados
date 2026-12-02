"""
Who may change a crew and its people (domain/services/crew_rules.py): a
holder of write:crews may change anything, a lead with write:crew_capacity
only the members who are not leads of the crews they lead and the presence
of those crews' members, and a member must be an active personal account.
"""

from datetime import UTC
from datetime import datetime

import pytest

from src.modules.fulfillment.domain.entities.crew import Crew
from src.modules.fulfillment.domain.entities.crew import CrewMember
from src.modules.fulfillment.domain.errors import InvalidCrewMemberError
from src.modules.fulfillment.domain.services.crew_rules import CrewRules
from src.modules.platform.domain.exceptions import InsufficientPermissionsError
from src.modules.platform.domain.value_objects.permission import Permission
from tests.factories import make_user

LEAD = 5


def _crew(*members: CrewMember) -> Crew:
    now = datetime(2026, 3, 2, tzinfo=UTC)
    return Crew(
        id=1,
        created=now,
        changed=now,
        changes=[],
        archived=False,
        name="Mill",
        note=None,
        members=list(members),
    )


def _lead(permissions=(Permission.WRITE_CREW_CAPACITY,)):
    return make_user(id=LEAD, permissions=list(permissions))


def test_a_lead_adds_and_removes_members_of_their_crew() -> None:
    crew = _crew(CrewMember(LEAD, is_lead=True), CrewMember(7))

    CrewRules.assert_can_change_members(
        _lead(), crew, crew.members, [CrewMember(LEAD, is_lead=True), CrewMember(8)]
    )


def test_a_lead_never_changes_the_leads() -> None:
    crew = _crew(CrewMember(LEAD, is_lead=True), CrewMember(7))

    with pytest.raises(InsufficientPermissionsError):
        CrewRules.assert_can_change_members(
            _lead(), crew, crew.members, [CrewMember(LEAD, is_lead=True), CrewMember(7, True)]
        )


def test_a_member_who_does_not_lead_changes_nothing() -> None:
    crew = _crew(CrewMember(LEAD), CrewMember(7))

    with pytest.raises(InsufficientPermissionsError):
        CrewRules.assert_can_change_members(_lead(), crew, crew.members, [CrewMember(LEAD)])


def test_write_crews_changes_any_crew() -> None:
    crew = _crew(CrewMember(7))

    CrewRules.assert_can_change_members(
        _lead([Permission.WRITE_CREWS]), crew, crew.members, [CrewMember(7, is_lead=True)]
    )


def test_presence_is_open_to_the_lead_of_a_crew_of_the_person() -> None:
    crews = [_crew(CrewMember(LEAD, is_lead=True), CrewMember(7))]

    CrewRules.assert_can_change_presence(_lead(), crews, 7)
    with pytest.raises(InsufficientPermissionsError):
        CrewRules.assert_can_change_presence(_lead(), crews, 9)
    with pytest.raises(InsufficientPermissionsError):
        CrewRules.assert_can_change_planning_figures(_lead())


def test_a_member_is_an_active_personal_account() -> None:
    CrewRules.assert_valid_member(make_user(id=7))
    for user in (
        make_user(id=8, is_active=False),
        make_user(id=9, is_systemuser=True),
        make_user(id=10, is_service_account=True),
        make_user(id=11, is_shared_account=True),
    ):
        with pytest.raises(InvalidCrewMemberError):
            CrewRules.assert_valid_member(user)
