"""
Repository interface for what planning knows about people and machines:
the person planning rows, the absences, the shift exceptions and the machine
planning rows.
"""

from datetime import date
from typing import Protocol
from typing import runtime_checkable

from src.modules.fulfillment.domain.entities.machine_planning import MachinePlanning
from src.modules.fulfillment.domain.entities.person_planning import PersonAbsence
from src.modules.fulfillment.domain.entities.person_planning import PersonPlanning
from src.modules.fulfillment.domain.entities.person_planning import PersonShiftException


@runtime_checkable
class IPersonPlanningRepository(Protocol):
    async def get_people_by_user_ids(self, user_ids: list[int]) -> list[PersonPlanning]:
        """The stored rows; a user without one is absent from the result."""
        ...

    async def save_person(self, item: PersonPlanning) -> PersonPlanning: ...

    async def get_absences(
        self, user_ids: list[int] | None, date_from: date, date_to: date
    ) -> list[PersonAbsence]:
        """The absences on the days from `date_from` to `date_to`, both
        included, of the given users or of everybody with None, by date."""
        ...

    async def get_absence_by_id(self, id: int) -> PersonAbsence | None: ...
    async def get_absence_on(self, user_id: int, day: date) -> PersonAbsence | None: ...
    async def save_absence(self, item: PersonAbsence) -> PersonAbsence: ...
    async def delete_absence(self, item: PersonAbsence) -> None: ...

    async def get_shift_exceptions(
        self, user_ids: list[int] | None, date_from: date, date_to: date
    ) -> list[PersonShiftException]:
        """The shift exceptions on the days from `date_from` to `date_to`,
        both included, of the given users or of everybody with None, by
        date."""
        ...

    async def get_shift_exception_by_id(self, id: int) -> PersonShiftException | None: ...
    async def get_shift_exception_on(
        self, user_id: int, day: date
    ) -> PersonShiftException | None: ...
    async def save_shift_exception(self, item: PersonShiftException) -> PersonShiftException: ...
    async def delete_shift_exception(self, item: PersonShiftException) -> None: ...

    async def get_machines_by_machine_ids(self, machine_ids: list[int]) -> list[MachinePlanning]:
        """The stored rows; a machine without one is absent from the result."""
        ...

    async def save_machine(self, item: MachinePlanning) -> MachinePlanning: ...
