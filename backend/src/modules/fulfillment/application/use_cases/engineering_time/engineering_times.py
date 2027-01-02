"""
Reads and keeps the engineering time of a made item revision. Entering time
is work on the item and needs write:made_items. The entries name people and
their hours, so reading them needs that or read:costs, and the amounts are
withheld without read:costs.

The cost is frozen when the entry is saved. An entry whose day no rate covers
waits, and CostEngineeringTimes fills it in once a rate does.
"""

from src.modules.catalogue.domain.errors import MadeItemNotFoundError
from src.modules.catalogue.ports.outbound.catalogue_queries import IMadeItemQueries
from src.modules.fulfillment.application.dto.engineering_time_dto import (
    CreateEngineeringTimeCommand,
)
from src.modules.fulfillment.application.dto.engineering_time_dto import EngineeringTimeResult
from src.modules.fulfillment.application.dto.engineering_time_dto import (
    UpdateEngineeringTimeCommand,
)
from src.modules.fulfillment.domain.entities.engineering_time import EngineeringTime
from src.modules.fulfillment.domain.errors import EngineeringTimeNotFoundError
from src.modules.fulfillment.domain.services.engineering_time_rules import apply_rate
from src.modules.fulfillment.domain.services.engineering_time_rules import assert_not_in_future
from src.modules.fulfillment.domain.services.engineering_time_rules import recompute
from src.modules.fulfillment.domain.value_objects.engineering_time_source import (
    EngineeringTimeSource,
)
from src.modules.fulfillment.ports.outbound.fulfillment_settings_repository import (
    IFulfillmentSettingsRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.cost_rate_repository import (
    ICostRateRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.engineering_time_repository import (
    IEngineeringTimeRepository,
)
from src.modules.platform.application.services.lookup import found_or_raise
from src.modules.platform.application.services.tenant_timezone import tenant_zone
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.exceptions import UserNotFoundError
from src.modules.platform.domain.services.cost_permission_rules import can_read_costs
from src.modules.platform.domain.services.crud_permission_rules import assert_has_permission
from src.modules.platform.domain.value_objects.permission import Permission
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.repositories.user_repository import IUserRepository
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork
from src.shared_kernel.domain.services.changelog_service import append_changelog
from src.shared_kernel.domain.services.clock import now_utc


def _result(entry: EngineeringTime, actor: User) -> EngineeringTimeResult:
    hidden = not can_read_costs(actor)
    shown = {"hourly": None, "amount": None} if hidden else {}
    return EngineeringTimeResult.model_validate({**vars(entry), **shown, "costs_hidden": hidden})


def _assert_can_write(actor: User) -> None:
    assert_has_permission(actor, Permission.WRITE_MADE_ITEMS, "change", "engineering time")


class GetEngineeringTimes:
    """Every entry of one made item revision, newest day first."""

    def __init__(self, entries: IEngineeringTimeRepository) -> None:
        self._entries = entries

    async def execute(self, actor: User, made_item_id: int) -> list[EngineeringTimeResult]:
        if not can_read_costs(actor):
            assert_has_permission(actor, Permission.WRITE_MADE_ITEMS, "read", "engineering time")
        return [_result(e, actor) for e in await self._entries.get_by_made_item_id(made_item_id)]


class _EngineeringTimeWrite:
    def __init__(
        self,
        entries: IEngineeringTimeRepository,
        rates: ICostRateRepository,
        users: IUserRepository,
        settings: IFulfillmentSettingsRepository,
        *,
        uow: IUnitOfWork,
    ) -> None:
        self._entries = entries
        self._rates = rates
        self._users = users
        self._settings = settings
        self._uow = uow

    async def _get(self, entry_id: int) -> EngineeringTime:
        return found_or_raise(
            await self._entries.get_by_id(entry_id),
            EngineeringTimeNotFoundError,
            f"Engineering time #{entry_id} not found.",
        )

    async def _check(self, cmd: UpdateEngineeringTimeCommand) -> None:
        found_or_raise(
            await self._users.get_by_id(cmd.person_id),
            UserNotFoundError,
            f"User #{cmd.person_id} not found.",
        )
        zone = await tenant_zone(self._settings)
        assert_not_in_future(cmd.worked_on, now_utc().astimezone(zone).date())

    async def _apply_rate(self, entry: EngineeringTime) -> None:
        apply_rate(entry, await self._rates.get_started_by(entry.worked_on))


class CreateEngineeringTime(_EngineeringTimeWrite):
    def __init__(
        self,
        entries: IEngineeringTimeRepository,
        rates: ICostRateRepository,
        users: IUserRepository,
        settings: IFulfillmentSettingsRepository,
        made_items: IMadeItemQueries,
        *,
        uow: IUnitOfWork,
    ) -> None:
        super().__init__(entries, rates, users, settings, uow=uow)
        self._made_items = made_items

    async def execute(
        self, actor: User, cmd: CreateEngineeringTimeCommand
    ) -> EngineeringTimeResult:
        _assert_can_write(actor)
        found_or_raise(
            await self._made_items.get_by_id(cmd.made_item_id),
            MadeItemNotFoundError,
            f"Made item #{cmd.made_item_id} not found.",
        )
        await self._check(cmd)
        now = now_utc()
        entry = EngineeringTime(
            id=0,
            created=now,
            changed=now,
            changes=append_changelog([], actor.full_name, "Engineering time entered."),
            made_item_id=cmd.made_item_id,
            person_id=cmd.person_id,
            worked_on=cmd.worked_on,
            minutes=cmd.minutes,
            source=EngineeringTimeSource.MANUAL,
            note=cmd.note,
            creator_id=actor.id,
        )
        await self._apply_rate(entry)
        saved = await self._entries.save(entry)
        await self._uow.commit()
        log.info(f"Entered engineering time #{saved.id} on made item #{saved.made_item_id}.")
        return _result(saved, actor)


class UpdateEngineeringTime(_EngineeringTimeWrite):
    async def execute(
        self, actor: User, entry_id: int, cmd: UpdateEngineeringTimeCommand
    ) -> EngineeringTimeResult:
        _assert_can_write(actor)
        entry = await self._get(entry_id)
        await self._check(cmd)
        before = f"{entry.minutes} min on {entry.worked_on.isoformat()}"
        same_day = entry.worked_on == cmd.worked_on
        entry.person_id = cmd.person_id
        entry.worked_on = cmd.worked_on
        entry.minutes = cmd.minutes
        entry.note = cmd.note
        if same_day and entry.rate_id is not None:
            recompute(entry)
        else:
            await self._apply_rate(entry)
        entry.changed = now_utc()
        entry.changes = append_changelog(
            entry.changes,
            actor.full_name,
            f"Engineering time corrected, was {before}, is {entry.minutes} min "
            f"on {entry.worked_on.isoformat()}.",
        )
        saved = await self._entries.save(entry)
        await self._uow.commit()
        log.info(f"Updated engineering time #{entry_id}.")
        return _result(saved, actor)


class DeleteEngineeringTime(_EngineeringTimeWrite):
    async def execute(self, actor: User, entry_id: int) -> None:
        _assert_can_write(actor)
        await self._entries.delete(await self._get(entry_id))
        await self._uow.commit()
        log.info(f"Deleted engineering time #{entry_id}.")


class CostEngineeringTimes:
    """Costs the entries that waited for a rate. Runs as a job."""

    def __init__(
        self, entries: IEngineeringTimeRepository, rates: ICostRateRepository, *, uow: IUnitOfWork
    ) -> None:
        self._entries = entries
        self._rates = rates
        self._uow = uow

    async def execute(self) -> int:
        waiting = await self._entries.get_uncosted()
        if not waiting:
            return 0
        rates = await self._rates.get_started_by(waiting[-1].worked_on)
        costed = [entry for entry in waiting if apply_rate(entry, rates)]
        for entry in costed:
            await self._entries.save(entry)
        if costed:
            await self._uow.commit()
            log.info(f"Costed {len(costed)} engineering time entries.")
        return len(costed)
