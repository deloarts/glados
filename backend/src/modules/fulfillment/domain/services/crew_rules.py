"""
Who may change crews, shifts and what planning knows about people, and
which values are valid. No I/O. A holder of write:crews may change all of
it. A holder of write:crew_capacity may, for the crews they lead, add and
remove members who are not leads, and set their members' default shifts
and absences; naming leads, the methods, the daily maximum and the
plannable share stay with write:crews.
"""

from collections.abc import Iterable

from src.modules.fulfillment.domain.entities.crew import Crew
from src.modules.fulfillment.domain.entities.crew import CrewMember
from src.modules.fulfillment.domain.errors import InvalidCrewMemberError
from src.modules.fulfillment.domain.errors import InvalidPlanningValueError
from src.modules.fulfillment.domain.value_objects.work_interval import MINUTES_PER_DAY
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.exceptions import InsufficientPermissionsError
from src.modules.platform.domain.services.crud_permission_rules import assert_has_permission
from src.modules.platform.domain.value_objects.permission import Permission


def _refuse(actor: User, action: str) -> InsufficientPermissionsError:
    return InsufficientPermissionsError(f"User #{actor.id} ({actor.full_name}) cannot {action}.")


def leads(actor: User, crews: Iterable[Crew], user_id: int) -> bool:
    """Whether the actor leads a crew the user is a member of."""
    return any(
        actor.id in crew.lead_ids and user_id in crew.member_ids
        for crew in crews
        if not crew.archived
    )


class CrewRules:
    @staticmethod
    def assert_can_manage(actor: User, action: str, noun: str) -> None:
        """Creating, renaming, archiving, restoring and placing crews and
        shifts, and every change of a crew's leads and methods."""
        assert_has_permission(actor, Permission.WRITE_CREWS, action, noun)

    @staticmethod
    def assert_can_change_members(
        actor: User, crew: Crew, before: list[CrewMember], after: list[CrewMember]
    ) -> None:
        """A lead may add and remove members who are not leads; the leads
        themselves stay as they are."""
        if actor.has_permission(Permission.WRITE_CREWS):
            return
        if not actor.has_permission(Permission.WRITE_CREW_CAPACITY) or actor.id not in (
            crew.lead_ids
        ):
            raise _refuse(actor, f"change the members of crew #{crew.id}")
        if {m.user_id for m in before if m.is_lead} != {m.user_id for m in after if m.is_lead}:
            raise _refuse(actor, f"change the leads of crew #{crew.id}")

    @staticmethod
    def assert_can_change_presence(actor: User, crews: Iterable[Crew], user_id: int) -> None:
        """A person's default shift and absences: write:crews, or the lead
        of a crew the person is a member of."""
        if actor.has_permission(Permission.WRITE_CREWS):
            return
        if actor.has_permission(Permission.WRITE_CREW_CAPACITY) and leads(actor, crews, user_id):
            return
        raise _refuse(actor, f"change the presence of user #{user_id}")

    @staticmethod
    def assert_can_change_planning_figures(actor: User) -> None:
        """A person's daily maximum and plannable share."""
        assert_has_permission(actor, Permission.WRITE_CREWS, "change", "planning figures")

    @staticmethod
    def assert_valid_member(user: User) -> None:
        if not user.is_active or user.is_systemuser:
            raise InvalidCrewMemberError(f"User #{user.id} is not an active person.")
        if user.is_service_account or user.is_shared_account:
            raise InvalidCrewMemberError(
                f"User #{user.id} is a service or shared account, not a person."
            )

    @staticmethod
    def assert_valid_share(value: float, name: str) -> None:
        if not 0 <= value <= 100:
            raise InvalidPlanningValueError(f"The {name} must lie between 0 and 100 percent.")

    @staticmethod
    def assert_valid_day_minutes(value: int | None, name: str) -> None:
        if value is not None and not 0 < value <= MINUTES_PER_DAY:
            raise InvalidPlanningValueError(
                f"The {name} must lie between 1 and {MINUTES_PER_DAY} minutes."
            )
