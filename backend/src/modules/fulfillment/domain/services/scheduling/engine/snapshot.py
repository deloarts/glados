"""The constructive engine's input and its stored form.

A snapshot holds exactly what one forward walk reads: the machine, pool and
manual queues of order contexts, the calendars, the pool members, the orders
without a machine, and the moment the run treats as now. It is immutable, so
the same snapshot dated twice gives the same result, and it serialises to a
canonical JSON form whose hash names the input of a stored run. Dates,
moments and time zones are tagged in that form, so it reads back into equal
contexts and calendars.
"""

import hashlib
import json
from collections.abc import Mapping
from collections.abc import Sequence
from dataclasses import dataclass
from dataclasses import fields
from datetime import UTC
from datetime import date
from datetime import datetime
from datetime import tzinfo
from typing import Any
from zoneinfo import ZoneInfo

from src.modules.fulfillment.domain.services.scheduling.machine_calendar import MachineCalendar
from src.modules.fulfillment.domain.services.scheduling.walk_context import OrderSchedulingContext
from src.modules.fulfillment.domain.services.scheduling.walk_context import PredecessorPosition
from src.modules.fulfillment.domain.value_objects.work_interval import WorkInterval


@dataclass(frozen=True)
class EngineSnapshot:
    """One run's input. The queues hold the orders as the walk receives them;
    pool_members lists the machines of each pool, and a pool missing there
    leaves its orders unassigned, as in the walk."""

    machine_queues: Mapping[int, Sequence[OrderSchedulingContext]]
    machine_calendars: Mapping[int, MachineCalendar]
    pool_queues: Mapping[int, Sequence[OrderSchedulingContext]]
    pool_members: Mapping[int, Sequence[int]]
    manual_queue: Sequence[OrderSchedulingContext]
    manual_calendar: MachineCalendar
    unassigned: Sequence[OrderSchedulingContext]
    now: datetime

    def contexts(self) -> list[OrderSchedulingContext]:
        """Every order of the snapshot, machine queues first, then pools,
        manual work and the orders without a machine."""
        result: list[OrderSchedulingContext] = []
        for queue in self.machine_queues.values():
            result.extend(queue)
        for queue in self.pool_queues.values():
            result.extend(queue)
        result.extend(self.manual_queue)
        result.extend(self.unassigned)
        return result


def snapshot_to_json(snapshot: EngineSnapshot) -> bytes:
    """The canonical JSON form: sorted keys and no whitespace, so equal
    snapshots give equal bytes and an equal hash."""
    document = {
        "machine_queues": {
            str(key): [_context(ctx) for ctx in queue]
            for key, queue in snapshot.machine_queues.items()
        },
        "machine_calendars": {
            str(key): _calendar(calendar) for key, calendar in snapshot.machine_calendars.items()
        },
        "pool_queues": {
            str(key): [_context(ctx) for ctx in queue]
            for key, queue in snapshot.pool_queues.items()
        },
        "pool_members": {str(key): list(ids) for key, ids in snapshot.pool_members.items()},
        "manual_queue": [_context(ctx) for ctx in snapshot.manual_queue],
        "manual_calendar": _calendar(snapshot.manual_calendar),
        "unassigned": [_context(ctx) for ctx in snapshot.unassigned],
        "now": _value(snapshot.now),
    }
    return json.dumps(document, sort_keys=True, separators=(",", ":")).encode()


def snapshot_hash(document: bytes) -> str:
    """The SHA-256 of a snapshot's canonical JSON, in hex."""
    return hashlib.sha256(document).hexdigest()


def snapshot_from_json(document: bytes) -> EngineSnapshot:
    """Reads a snapshot back from its canonical JSON form."""
    data = json.loads(document, object_hook=_tagged)
    return EngineSnapshot(
        machine_queues={
            int(key): [_read_context(c) for c in queue]
            for key, queue in data["machine_queues"].items()
        },
        machine_calendars={
            int(key): _read_calendar(c) for key, c in data["machine_calendars"].items()
        },
        pool_queues={
            int(key): [_read_context(c) for c in queue]
            for key, queue in data["pool_queues"].items()
        },
        pool_members={int(key): list(ids) for key, ids in data["pool_members"].items()},
        manual_queue=[_read_context(c) for c in data["manual_queue"]],
        manual_calendar=_read_calendar(data["manual_calendar"]),
        unassigned=[_read_context(c) for c in data["unassigned"]],
        now=data["now"],
    )


def _zone_key(zone: tzinfo) -> str:
    if isinstance(zone, ZoneInfo):
        return zone.key
    if zone.utcoffset(None) is not None and zone.utcoffset(None) == UTC.utcoffset(None):
        return "UTC"
    raise ValueError(f"time zone {zone!r} has no name to store")


def _value(value: Any) -> Any:
    """A context or calendar value in the JSON form. A moment is tagged
    before a day, since every datetime is also a date."""
    if isinstance(value, datetime):
        return {"$dt": value.isoformat()}
    if isinstance(value, date):
        return {"$d": value.isoformat()}
    if isinstance(value, tzinfo):
        return {"$tz": _zone_key(value)}
    if isinstance(value, PredecessorPosition):
        return {f.name: _value(getattr(value, f.name)) for f in fields(value)}
    if isinstance(value, tuple | list):
        return [_value(v) for v in value]
    return value


def _tagged(obj: dict[str, Any]) -> Any:
    if obj.keys() == {"$dt"}:
        return datetime.fromisoformat(obj["$dt"])
    if obj.keys() == {"$d"}:
        return date.fromisoformat(obj["$d"])
    if obj.keys() == {"$tz"}:
        return UTC if obj["$tz"] == "UTC" else ZoneInfo(obj["$tz"])
    return obj


def _context(ctx: OrderSchedulingContext) -> dict[str, Any]:
    return {f.name: _value(getattr(ctx, f.name)) for f in fields(ctx)}


def _read_context(data: dict[str, Any]) -> OrderSchedulingContext:
    values = dict(data)
    values["predecessor_positions"] = tuple(
        PredecessorPosition(**p) for p in values.get("predecessor_positions", [])
    )
    return OrderSchedulingContext(**values)


def _intervals(intervals: Sequence[WorkInterval]) -> list[list[int]]:
    return [[i.start_minute, i.minutes] for i in intervals]


def _calendar(calendar: MachineCalendar) -> dict[str, Any]:
    return {
        "weekly": {str(day): _intervals(hours) for day, hours in calendar.weekly.items()},
        "exceptions": {
            day.isoformat(): _intervals(hours) for day, hours in calendar.exceptions.items()
        },
        "zone": _value(calendar.zone),
        "holidays": sorted(day.isoformat() for day in calendar.holidays),
        "blocked": [[_value(start), _value(end)] for start, end in calendar.blocked],
    }


def _read_intervals(data: list[list[int]]) -> tuple[WorkInterval, ...]:
    return tuple(WorkInterval(start, minutes) for start, minutes in data)


def _read_calendar(data: dict[str, Any]) -> MachineCalendar:
    return MachineCalendar(
        weekly={int(day): _read_intervals(hours) for day, hours in data["weekly"].items()},
        exceptions={
            date.fromisoformat(day): _read_intervals(hours)
            for day, hours in data["exceptions"].items()
        },
        zone=data["zone"],
        holidays=frozenset(date.fromisoformat(day) for day in data["holidays"]),
        blocked=tuple((start, end) for start, end in data["blocked"]),
    )
