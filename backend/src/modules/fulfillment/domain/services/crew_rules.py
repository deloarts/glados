"""
Who may change crews, shifts and what planning knows about people, and
which values are valid. No I/O. A holder of write:crews may change all of
it. A holder of write:crew_capacity may, for the crews they lead, add and
remove members who are not leads, and set their members' default shifts,
absences and shift exceptions; naming leads, the methods, the daily maximum and the
plannable share stay with write:crews.
"""

from collections.abc import Iterable
from datetime import date

from src.modules.fulfillment.domain.entities.crew import Crew
from src.modules.fulfillment.domain.entities.crew import CrewMember
from src.modules.fulfillment.domain.entities.shift import Shift
from src.modules.fulfillment.domain.errors import InvalidCrewMemberError
from src.modules.fulfillment.domain.errors import InvalidPlanningValueError
from src.modules.fulfillment.domain.errors import ShiftArchivedError
from src.modules.fulfillment.domain.errors import ShiftExceptionWithoutShiftError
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
        """A person's default shift, absences and shift exceptions:
        write:crews, or the lead of a crew the person is a member of."""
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

    @staticmethod
    def assert_valid_shift_exception(
        day: date,
        extra_minutes: int | None,
        named: Shift | None,
        default: Shift | None,
        holidays: frozenset[date],
    ) -> None:
        """An exception names a shift, extra minutes or both. A named shift
        needs hours on the day's weekday, since a day off is an absence, and
        it opens a plant holiday. Extra minutes alone lengthen the default
        shift, so they need it to have hours that day, and a holiday stays
        closed to them."""
        if named is None and extra_minutes is None:
            raise InvalidPlanningValueError(
                "A shift exception needs a shift, extra minutes or both."
            )
        if named is not None:
            if not named.has_hours_on(day):
                raise ShiftExceptionWithoutShiftError(
                    f"The shift {named.name} has no hours on {day.isoformat()}. "
                    "A day off is entered as an absence."
                )
            return
        if day in holidays:
            raise ShiftExceptionWithoutShiftError(
                f"{day.isoformat()} is a plant holiday, so the exception has to name the shift "
                "worked that day."
            )
        if default is None or not default.has_hours_on(day):
            raise ShiftExceptionWithoutShiftError(
                f"The person has no shift on {day.isoformat()}, so the exception has to name "
                "a shift with hours on that day."
            )

    @staticmethod
    def assert_shift_usable(shift: Shift, kept_shift_id: int | None) -> None:
        """An archived shift is not named in a new exception. An exception
        that already names it keeps it when it is saved again."""
        if shift.archived and shift.id != kept_shift_id:
            raise ShiftArchivedError(
                f"The shift {shift.name} is archived and cannot be named in a shift exception."
            )
