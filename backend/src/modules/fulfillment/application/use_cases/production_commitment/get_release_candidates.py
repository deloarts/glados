"""
The lots a planner may release, for the release dialog: every open lot that
is not released yet and has open orders, with when the material of its
first step is there, when its first open order is forecast to start, and
whether it is ready for release (lot_release.py). In automatic mode these
are the exceptions, since the release mode releases every ready lot by
itself. Read from the dates the last recompute stored, soonest forecast
first.
"""

from datetime import datetime

from src.modules.fulfillment.application.dto.production_commitment_dto import ReleaseCandidateResult
from src.modules.fulfillment.application.services.commitments import commit_horizon
from src.modules.fulfillment.application.services.promise_material import resolve_material_readiness
from src.modules.fulfillment.application.services.scheduling_context import SchedulingRepos
from src.modules.fulfillment.domain.services.commitment_rules import day_of
from src.modules.fulfillment.domain.services.commitment_rules import is_open
from src.modules.fulfillment.domain.services.lot_release import ready_for_release
from src.modules.fulfillment.ports.outbound.repositories.machine_calendar_repository import (
    IMachineCalendarRepository,
)
from src.modules.platform.application.services.tenant_timezone import tenant_zone
from src.shared_kernel.domain.services.clock import as_utc
from src.shared_kernel.domain.services.clock import now_utc


class GetReleaseCandidates:
    def __init__(self, repos: SchedulingRepos, calendar_repo: IMachineCalendarRepository) -> None:
        self._repos = repos
        self._calendars = calendar_repo

    async def execute(self) -> list[ReleaseCandidateResult]:
        lots = await self._repos.lots.get_unreleased_open()
        position_lot = {position.id: lot.id for lot in lots for position in lot.positions}
        orders = (
            await self._repos.orders.get_by_lot_position_ids(sorted(position_lot))
            if position_lot
            else []
        )
        starts: dict[int, list[datetime]] = {}
        for order in orders:
            if is_open(order):
                dated = starts.setdefault(position_lot[order.lot_position_id], [])
                if order.planned_start is not None:
                    dated.append(as_utc(order.planned_start))
        with_orders = [lot for lot in lots if lot.id in starts]
        if not with_orders:
            return []
        planning = await self._repos.settings.get_planning()
        zone = await tenant_zone(self._repos.settings)
        now = now_utc()
        horizon_end = (await commit_horizon(self._repos.settings, self._calendars, now)).last_day
        material = await resolve_material_readiness(
            with_orders,
            self._repos,
            planning.default_material_lead_days,
            zone=zone,
            today=day_of(now, zone),
        )
        candidates = []
        for lot in with_orders:
            start = min(starts[lot.id], default=None)
            readiness = material[lot.id]
            candidates.append(
                ReleaseCandidateResult(
                    lot_id=lot.id,
                    lot_number=lot.lot_number,
                    project_number=lot.project_number,
                    made_item_part_number=lot.made_item_part_number,
                    made_item_article_name=lot.made_item_article_name,
                    material=readiness.kind,
                    material_day=readiness.day,
                    forecast_start=start,
                    ready=ready_for_release(readiness, horizon_end),
                )
            )
        return sorted(
            candidates,
            key=lambda c: (
                c.forecast_start is None,
                c.forecast_start.timestamp() if c.forecast_start is not None else 0.0,
                c.lot_id,
            ),
        )
