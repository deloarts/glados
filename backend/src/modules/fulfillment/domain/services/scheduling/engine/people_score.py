"""The people terms of a schedule's score, from the engine's record of its
own run: what its phases drew, what waited for people, and what the people
on shift could not give.
"""

from dataclasses import dataclass
from datetime import UTC
from datetime import datetime

from src.modules.fulfillment.domain.services.scheduling.engine.people import PeopleRecord

_LATEST = datetime.max.replace(tzinfo=UTC)


@dataclass(frozen=True)
class PeopleScore:
    # Minutes the windows need beyond what the people on shift have.
    people_overload_minutes: int
    # The orders whose windows need such minutes.
    people_overloaded_orders: int
    # The orders a phase of which waited for people.
    people_waiting_orders: int
    # The orders left undated because no qualified person had minutes.
    no_crew_hours_orders: int


def score_people(record: PeopleRecord) -> PeopleScore:
    overloaded = [o for o in record.orders.values() if o.overload_minutes > 0.5]
    return PeopleScore(
        people_overload_minutes=round(sum(o.overload_minutes for o in record.orders.values())),
        people_overloaded_orders=len(overloaded),
        people_waiting_orders=sum(1 for o in record.orders.values() if o.waited),
        no_crew_hours_orders=len(record.no_crew_hours),
    )
