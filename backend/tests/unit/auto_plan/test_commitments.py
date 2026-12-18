"""
Auto-Plan and the floor's commitment: a committed order stays where it is
unless the planner asks to re-plan the committed horizon, which needs the
planning permission; the review lists the committed orders the draft
breaks; and a confirmed draft commits its placements inside the horizon.
"""

from dataclasses import replace
from datetime import UTC
from datetime import date
from datetime import datetime
from datetime import timedelta

import pytest

from src.modules.fulfillment.application.dto.production_schedule_dto import AutoPlanCommand
from src.modules.platform.domain.exceptions import ForbiddenError
from tests.unit._scheduling_clock import pin_scheduling_clock
from tests.unit.auto_plan._helpers import SYSTEM_ACTOR
from tests.unit.auto_plan._helpers import build_auto_plan
from tests.unit.auto_plan._helpers import make_lot
from tests.unit.auto_plan._helpers import make_machine
from tests.unit.auto_plan._helpers import make_order

# Monday 2026-01-05, early morning in the tenant's zone.
_NOW = datetime(2026, 1, 5, 6, tzinfo=UTC)
_MACHINES = AutoPlanCommand(planning_level="machines")


def _committed_on_thursday(order_id: int, lot_id: int, queue_sequence: int = 1):
    start = datetime(2026, 1, 8, 7, tzinfo=UTC)
    order = make_order(
        order_id,
        lot_id,
        machine_id=1,
        queue_sequence=queue_sequence,
        planned_start=start,
        planned_end=start + timedelta(hours=1),
    )
    return replace(order, committed_plan_id=3, committed_day=date(2026, 1, 8))


async def test_a_committed_order_is_left_in_place(monkeypatch) -> None:
    pin_scheduling_clock(monkeypatch, _NOW)
    committed = _committed_on_thursday(1, 1)
    provisional = make_order(2, 2, machine_id=1, queue_sequence=2)
    auto_plan, _repo = build_auto_plan(
        [make_lot(1), make_lot(2)], [committed, provisional], [make_machine(1)]
    )

    result = await auto_plan.execute(SYSTEM_ACTOR, _MACHINES)

    assert result.skipped_committed == 1
    assert 1 not in {p.order_id for p in result.proposals}


async def test_re_planning_the_committed_horizon_needs_the_planning_permission(
    monkeypatch,
) -> None:
    pin_scheduling_clock(monkeypatch, _NOW)
    auto_plan, _repo = build_auto_plan(
        [make_lot(1)], [_committed_on_thursday(1, 1)], [make_machine(1)]
    )
    assigner = replace(SYSTEM_ACTOR, is_systemuser=False, permissions=["write:production_orders"])
    cmd = _MACHINES.model_copy(update={"replan_committed": True})

    with pytest.raises(ForbiddenError):
        await auto_plan.execute(assigner, cmd)
    result = await auto_plan.execute(SYSTEM_ACTOR, cmd)

    assert result.skipped_committed == 0


async def test_a_re_planning_run_counts_no_committed_order_it_left_for_another_reason(
    monkeypatch,
) -> None:
    # At the pools level an order on a machine is no candidate, committed or not.
    pin_scheduling_clock(monkeypatch, _NOW)
    auto_plan, _repo = build_auto_plan(
        [make_lot(1)], [_committed_on_thursday(1, 1)], [make_machine(1)]
    )
    cmd = AutoPlanCommand(planning_level="pools", replan_committed=True)

    result = await auto_plan.execute(SYSTEM_ACTOR, cmd)

    assert result.skipped_committed == 0


async def test_the_review_lists_a_commitment_the_draft_breaks(monkeypatch) -> None:
    # Committed for Thursday; nothing waits ahead of it, so the draft dates
    # it this Monday, another day than both its committed and its old one.
    pin_scheduling_clock(monkeypatch, _NOW)
    committed = _committed_on_thursday(1, 1)
    provisional = make_order(2, 2, machine_id=1, queue_sequence=2)
    auto_plan, _repo = build_auto_plan(
        [make_lot(1), make_lot(2)], [committed, provisional], [make_machine(1)]
    )

    result = await auto_plan.execute(SYSTEM_ACTOR, _MACHINES)

    assert result.draft is not None
    [broken] = result.draft.broken_commitments
    assert (broken.order_id, broken.committed_day) == (1, date(2026, 1, 8))
    assert result.draft.shifted_commitments == []


async def test_a_confirmed_draft_commits_its_placements_inside_the_horizon(monkeypatch) -> None:
    pin_scheduling_clock(monkeypatch, _NOW)
    order = make_order(1, 1, machine_id=1)
    auto_plan, repo = build_auto_plan(
        [make_lot(1)], [order], [make_machine(1)], with_commitments=True
    )

    result = await auto_plan.execute(SYSTEM_ACTOR, _MACHINES)
    await auto_plan.confirm(SYSTEM_ACTOR, result.draft.id)

    placed = repo.orders[1]
    assert placed.planned_start is not None
    assert placed.committed_plan_id is not None
    assert placed.committed_day == date(2026, 1, 5)


async def test_a_confirm_commits_only_the_promises_of_lots_it_committed(monkeypatch) -> None:
    # A week-long order fills the horizon, so the next one starts beyond it.
    pin_scheduling_clock(monkeypatch, _NOW)
    long = make_order(1, 1, duration_minutes=5 * 24 * 60, machine_id=1)
    after = make_order(2, 2, machine_id=1, queue_sequence=2)
    auto_plan, repo = build_auto_plan(
        [make_lot(1), make_lot(2)], [long, after], [make_machine(1)], with_commitments=True
    )

    result = await auto_plan.execute(SYSTEM_ACTOR, _MACHINES)
    await auto_plan.confirm(SYSTEM_ACTOR, result.draft.id)

    assert repo.orders[1].committed_plan_id is not None
    assert repo.orders[2].committed_plan_id is None
    promises = auto_plan._commitments._promises  # type: ignore[union-attr]
    assert [lots for _plan, lots, _overwrite in promises.commits] == [[1]]


async def test_a_confirm_without_commitments_commits_nothing(monkeypatch) -> None:
    pin_scheduling_clock(monkeypatch, _NOW)
    auto_plan, repo = build_auto_plan(
        [make_lot(1)], [make_order(1, 1, machine_id=1)], [make_machine(1)]
    )

    result = await auto_plan.execute(SYSTEM_ACTOR, _MACHINES)
    await auto_plan.confirm(SYSTEM_ACTOR, result.draft.id)

    assert repo.orders[1].committed_plan_id is None
