"""
The Auto-Plan draft and its review. A draft keeps the plan as the write
reads it (queue_plan_writer.QueuePlan) and the response time it was dated
with, for DRAFT_TTL_SECONDS, one per user. Its review shows every placed
order before and after with the engine's dates and flags, the open orders
the draft would move to another day without placing them, the committed
orders it shifts or whose commitment it breaks (commitment_rules.py), and
the lots and projects whose promise it would change. Everything here reads the engine's
dating of the draft (RecomputeMachineSchedule.date_scenario); nothing is
written.
"""

from collections.abc import Mapping
from copy import copy
from dataclasses import dataclass
from datetime import datetime

from pydantic import TypeAdapter
from pydantic import ValidationError

from src.modules.fulfillment.application.dto.production_schedule_dto import AutoPlanOrderDiff
from src.modules.fulfillment.application.dto.production_schedule_dto import CommitmentChangeDto
from src.modules.fulfillment.application.dto.production_schedule_dto import PromiseChangeDto
from src.modules.fulfillment.application.dto.production_schedule_dto import RedatedOrder
from src.modules.fulfillment.application.services.promise_service import IPromisePreview
from src.modules.fulfillment.application.services.promise_service import PromiseChange
from src.modules.fulfillment.application.services.promise_service import walk_outcome
from src.modules.fulfillment.application.services.queue_plan_writer import QueuePlan
from src.modules.fulfillment.application.use_cases.production_schedule._redated import (
    redated_with_lots,
)
from src.modules.fulfillment.application.use_cases.production_schedule._redated import window_of
from src.modules.fulfillment.application.use_cases.production_schedule.recompute_machine_schedule import (
    ScenarioDating,
)
from src.modules.fulfillment.domain.entities.production_order import ProductionOrder
from src.modules.fulfillment.domain.services.commitment_rules import CommitmentChange
from src.modules.fulfillment.domain.services.commitment_rules import commitment_changes
from src.modules.fulfillment.domain.services.scheduling import ScheduledOrder
from src.modules.fulfillment.ports.outbound.repositories.production_lot_repository import (
    IProductionLotRepository,
)

# How long a draft waits for its review.
DRAFT_TTL_SECONDS = 60 * 60

# Each placed order's (machine_id, machine_pool_id, queue_sequence,
# planned_start, planned_end) before the run.
BeforeSnapshot = dict[int, tuple[int | None, int | None, int, datetime | None, datetime | None]]


@dataclass(frozen=True)
class AutoPlanDraftRecord:
    id: str
    plan: QueuePlan
    response_time_days: int

    def to_json(self) -> str:
        return _RECORD.dump_json(self).decode()

    @classmethod
    def from_json(cls, payload: str) -> "AutoPlanDraftRecord | None":
        """The stored draft, or None for one stored in an older shape, which
        a release in between may leave behind until it expires."""
        try:
            return _RECORD.validate_json(payload)
        except ValidationError:
            return None


_RECORD = TypeAdapter(AutoPlanDraftRecord)


@dataclass(frozen=True)
class DraftReview:
    proposals: list[AutoPlanOrderDiff]
    redated: list[RedatedOrder]
    kept_day: int
    lots: list[PromiseChangeDto]
    projects: list[PromiseChangeDto]
    shifted_commitments: list[CommitmentChangeDto]
    broken_commitments: list[CommitmentChangeDto]


def _commitment(change: CommitmentChange) -> CommitmentChangeDto:
    return CommitmentChangeDto(
        order_id=change.order_id,
        production_order_number=change.production_order_number,
        lot_number=change.lot_number,
        made_item_part_number=change.made_item_part_number,
        made_item_revision=change.made_item_revision,
        committed_day=change.committed_day,
        before_planned_start=change.start_before,
        after_planned_start=change.start_after,
        moved=change.moved,
    )


def proposals(
    before: BeforeSnapshot,
    orders: Mapping[int, ProductionOrder],
    dated: Mapping[int, ScheduledOrder] | None = None,
) -> list[AutoPlanOrderDiff]:
    """Each placed order's queue and window before the run against its queue
    and window after it: the engine's window and flags when `dated` is
    given, else the order's own window."""
    diffs: list[AutoPlanOrderDiff] = []
    for order_id, (machine_id, pool_id, sequence, start, end) in before.items():
        order = orders.get(order_id)
        if order is None:
            continue
        after_start, after_end, conflicts = order.planned_start, order.planned_end, []
        if dated is not None:
            scheduled = dated.get(order_id)
            after_start = scheduled.planned_start if scheduled else None
            after_end = scheduled.planned_end if scheduled else None
            conflicts = list(scheduled.conflicts) if scheduled else []
        diffs.append(
            AutoPlanOrderDiff(
                order_id=order.id,
                production_order_number=order.production_order_number,
                lot_number=order.lot_number,
                made_item_part_number=order.made_item_part_number,
                made_item_revision=order.made_item_revision,
                before_machine_id=machine_id,
                after_machine_id=order.machine_id,
                before_machine_pool_id=pool_id,
                after_machine_pool_id=order.machine_pool_id,
                before_queue_sequence=sequence,
                after_queue_sequence=order.queue_sequence,
                before_planned_start=start,
                before_planned_end=end,
                after_planned_start=after_start,
                after_planned_end=after_end,
                conflicts=conflicts,
            )
        )
    return diffs


def _change(change: PromiseChange) -> PromiseChangeDto:
    return PromiseChangeDto(
        id=change.id,
        number=change.number,
        target_date=change.target_date,
        before_status=change.before_status.value if change.before_status is not None else None,
        after_status=change.after_status.value,
        before_finish=change.before_finish,
        after_finish=change.after_finish,
        project_number=change.project_number,
        turns=change.turns,
    )


async def draft_review(
    scenario: ScenarioDating,
    before: BeforeSnapshot,
    planned: Mapping[int, ProductionOrder],
    lots: IProductionLotRepository,
    preview: IPromisePreview,
) -> DraftReview:
    """The review of a draft the engine dated. The draft's dates are
    compared with the windows of the stored orders the scenario was dated
    from."""
    result = scenario.dating.result
    assert result is not None  # the caller refuses a draft the engine could not date
    dated = {s.order_id: s for s in result.all_orders()}
    after: list[ProductionOrder] = []
    for order in scenario.orders_by_id.values():
        row = copy(order)
        scheduled = dated.get(order.id)
        if scheduled is not None:
            row.planned_start, row.planned_end = scheduled.planned_start, scheduled.planned_end
        after.append(row)
    windows = {o.id: window_of(o) for o in scenario.stored}
    redated, kept_day = await redated_with_lots(
        windows, after, set(before), result, lots, scenario.zone
    )
    promises = await preview.preview(walk_outcome(result, scenario.now, scenario.cycle_order_ids))
    shifted, broken = commitment_changes(scenario.stored, {o.id: o for o in after}, scenario.zone)
    return DraftReview(
        proposals=proposals(before, planned, dated),
        redated=redated,
        kept_day=kept_day,
        lots=[_change(c) for c in promises.lots],
        projects=[_change(c) for c in promises.projects],
        shifted_commitments=[_commitment(c) for c in shifted],
        broken_commitments=[_commitment(c) for c in broken],
    )
