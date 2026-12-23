"""Releasing lots to the floor (domain/services/lot_release.py): the lots
the release mode releases on every schedule recompute, and the lots a
planner releases. Release only stamps the lot. Its orders move to their
place in the queue with the next recompute and are committed with the next
extension of the commitment, at the forecast that recompute gives them."""

from collections.abc import Sequence
from datetime import datetime
from datetime import tzinfo

from src.modules.fulfillment.application.services.commitments import commit_horizon
from src.modules.fulfillment.application.services.promise_material import resolve_material_readiness
from src.modules.fulfillment.application.services.scheduling_context import SchedulingRepos
from src.modules.fulfillment.domain.entities.admin_settings.planning import AdminPlanningSettings
from src.modules.fulfillment.domain.entities.production_lot import ProductionLot
from src.modules.fulfillment.domain.services.commitment_rules import day_of
from src.modules.fulfillment.domain.services.lot_event_service import build_lot_event
from src.modules.fulfillment.domain.services.lot_release import can_be_released
from src.modules.fulfillment.domain.services.lot_release import ready_for_release
from src.modules.fulfillment.domain.services.lot_release import releases_by_itself
from src.modules.fulfillment.domain.value_objects.lot_event_type import LotEventType
from src.modules.fulfillment.domain.value_objects.release_mode import ReleaseMode
from src.modules.fulfillment.ports.outbound.fulfillment_settings_repository import (
    IFulfillmentSettingsRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.machine_calendar_repository import (
    IMachineCalendarRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_lot_repository import (
    IProductionLotRepository,
)
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.services.edit_version import bump_edit_version
from src.modules.platform.infrastructure.logging.logger import log
from src.shared_kernel.domain.services.changelog_service import append_changelog

_RELEASED = "Lot released to the floor."


async def release_due_lots(
    lots: Sequence[ProductionLot],
    repos: SchedulingRepos,
    settings: IFulfillmentSettingsRepository,
    calendars: IMachineCalendarRepository,
    planning: AdminPlanningSettings,
    *,
    zone: tzinfo,
    now: datetime,
) -> list[ProductionLot]:
    """Stamps every lot of `lots` the release mode releases by itself, in
    place, and saves the stamps. The schedule recompute runs it before it
    dates the orders, so the dating already sees them."""
    candidates = [lot for lot in lots if can_be_released(lot)]
    if not candidates:
        return []
    mode = planning.release_mode
    ready: set[int] = set()
    if mode is ReleaseMode.AUTOMATIC:
        horizon_end = (await commit_horizon(settings, calendars, now)).last_day
        material = await resolve_material_readiness(
            candidates,
            repos,
            planning.default_material_lead_days,
            zone=zone,
            today=day_of(now, zone),
        )
        ready = {lot.id for lot in candidates if ready_for_release(material[lot.id], horizon_end)}
    due = [lot for lot in candidates if releases_by_itself(lot, mode, ready=lot.id in ready)]
    for lot in due:
        lot.released_at = now
        lot.released_by_id = None
    if due:
        await repos.lots.save_automatic_releases([lot.id for lot in due], now)
        log.info(f"Released {len(due)} lot(s) by the release mode ({mode.value}).")
    return due


async def release_by_planner(
    lots: Sequence[ProductionLot],
    lot_repo: IProductionLotRepository,
    actor: User,
    now: datetime,
) -> int:
    """Releases every lot of `lots` not released yet for a planner, with a
    changelog line and a lot event, and returns how many it released. The
    caller checks the permission, commits the unit of work and runs the
    recompute."""
    due = [lot for lot in lots if can_be_released(lot)]
    for lot in due:
        lot.released_at = now
        lot.released_by_id = actor.id
        lot.changed = now
        lot.changes = append_changelog(lot.changes, actor.full_name, _RELEASED)
        bump_edit_version(lot)
        await lot_repo.save(lot)
        await lot_repo.record_event(
            build_lot_event(lot.id, actor, LotEventType.LOT_RELEASED, "lot", _RELEASED)
        )
    return len(due)
