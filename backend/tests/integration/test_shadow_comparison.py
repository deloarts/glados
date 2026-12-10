"""
The shadow run against the real repositories on SQLite: nothing is recorded
in the current mode; in the shadow mode one run dates the walk's inputs with
the walk and the engine, writes nothing to the orders, stores the engine's
dates with the scores, the comparison and the compressed snapshot under its
hash, and the KPI route reads it back. The stored snapshot carries the
engine's planning inputs: every order's priority and every machine's
planning row. Once a crew exists the run with people is a third column, and
every column counts the people terms. The experimental mode cannot be
chosen yet.
"""

import zlib
from datetime import UTC
from datetime import datetime

from sqlalchemy import select
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.fulfillment.adapters.inbound.api.deps.production import (
    build_record_shadow_comparison,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.production_order_model import (
    ProductionOrderOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.production_plan_model import (
    ProductionPlanOrmModel,
)
from src.modules.fulfillment.domain.services.scheduling.engine import snapshot_from_json
from src.modules.fulfillment.domain.services.scheduling.engine import snapshot_hash
from src.modules.fulfillment.domain.services.scheduling.engine import snapshot_to_json
from src.modules.fulfillment.domain.value_objects.plan_kind import PlanKind
from src.modules.platform.domain.value_objects.permission import Permission
from tests.integration import _lifecycle_seed as seed

API = "/api/v1/web"
# A Tuesday morning, well inside the working week.
NOW = datetime(2026, 3, 3, 7, 0, tzinfo=UTC)


async def _seed_chain(db: AsyncSession, machine_id: int) -> list[int]:
    """One rework lot, which waits for no raw material, with two positions
    in sequence on the machine."""
    lot = await seed.lot(db, "in_progress", source_made_item_id=1)
    first = await seed.position(db, lot, "internal", "pending", sequence=1)
    second = await seed.position(db, lot, "internal", "pending", sequence=2)
    orders = [
        await seed.production_order(
            db,
            position,
            "queued",
            machine_id=machine_id,
            queue_sequence=sequence,
            estimated_duration_minutes=90,
        )
        for sequence, position in enumerate((first, second), start=1)
    ]
    await seed.settle(db)
    return [o.id for o in orders]


async def test_the_shadow_run_records_both_schedulers_and_writes_no_order(
    auth_client, db: AsyncSession
) -> None:
    admin = await auth_client(
        permissions=[Permission.READ_SETTINGS, Permission.WRITE_SETTINGS, Permission.WRITE_MACHINES]
    )
    machine = await admin.post(
        f"{API}/production-machines/",
        json={"internal_name": "Mill", "vendor": "DMG", "model": "DMU"},
    )
    assert machine.status_code == 201, machine.text
    order_ids = await _seed_chain(db, machine.json()["id"])

    assert await build_record_shadow_comparison(db).execute("nightly", now=NOW) is None
    response = await admin.put(f"{API}/admin/settings/planning", json={"scheduler_mode": "shadow"})
    assert response.status_code == 200, response.text
    assert response.json()["scheduler_mode"] == "shadow"

    plan = await build_record_shadow_comparison(db).execute("nightly", now=NOW)

    assert plan is not None
    assert (plan.kind, plan.engine) == (PlanKind.SHADOW, "constructive")
    assert plan.score is not None and plan.score["failure"] is None
    assert plan.score["comparison"]["moved"] == 0
    assert plan.score["walk"] == plan.score["engine"]
    assert plan.score["walk"]["undated_orders"] == 0
    assert sorted(e.production_order_id for e in plan.entries) == order_ids
    stored = (
        await db.execute(
            select(ProductionPlanOrmModel.snapshot, ProductionPlanOrmModel.input_hash).where(
                ProductionPlanOrmModel.id == plan.id
            )
        )
    ).one()
    assert stored.snapshot is not None
    document = zlib.decompress(stored.snapshot)
    assert snapshot_hash(document) == stored.input_hash
    assert snapshot_to_json(snapshot_from_json(document)) == document
    rows = (
        await db.scalars(
            select(ProductionOrderOrmModel.planned_start).where(
                ProductionOrderOrmModel.id.in_(order_ids)
            )
        )
    ).all()
    assert rows == [None, None]

    read = (await admin.get(f"{API}/production-schedule/shadow-comparison")).json()
    assert read["mode"] == "shadow"
    assert read["latest"]["trigger"] == "nightly"
    assert read["latest"]["orders"] == 2
    assert read["latest"]["comparison"]["moved"] == 0
    assert read["latest"]["failure"] is None


async def test_the_stored_snapshot_carries_the_engines_planning_inputs(
    auth_client, db: AsyncSession
) -> None:
    admin = await auth_client(
        permissions=[Permission.READ_SETTINGS, Permission.WRITE_SETTINGS, Permission.WRITE_MACHINES]
    )
    machine = await admin.post(
        f"{API}/production-machines/",
        json={"internal_name": "Lathe", "vendor": "DMG", "model": "CTX"},
    )
    assert machine.status_code == 201, machine.text
    machine_id = machine.json()["id"]
    first, second = await _seed_chain(db, machine_id)
    await db.execute(
        update(ProductionOrderOrmModel)
        .where(ProductionOrderOrmModel.id == second)
        .values(priority="critical")
    )
    await db.commit()
    response = await admin.put(f"{API}/admin/settings/planning", json={"scheduler_mode": "shadow"})
    assert response.status_code == 200, response.text

    plan = await build_record_shadow_comparison(db).execute("nightly", now=NOW)

    assert plan is not None and plan.engine_version == "3"
    snapshot_bytes = await db.scalar(
        select(ProductionPlanOrmModel.snapshot).where(ProductionPlanOrmModel.id == plan.id)
    )
    assert snapshot_bytes is not None
    planning = snapshot_from_json(zlib.decompress(snapshot_bytes)).planning
    assert planning is not None
    assert {order_id: o.priority_rank for order_id, o in planning.orders.items()} == {
        first: 2,
        second: 0,
    }
    row = planning.machines[machine_id]
    assert (row.tending_load, row.default_unattended_share, row.plannable_share) == (
        100.0,
        0.0,
        90.0,
    )
    assert (planning.crews, planning.people, dict(planning.absences)) == ((), (), {})
    assert plan.score is not None and plan.score["comparison"]["moved"] == 0


async def test_with_a_crew_every_column_counts_the_people_terms(
    auth_client, create_user, db: AsyncSession
) -> None:
    admin = await auth_client(
        permissions=[
            Permission.READ_SETTINGS,
            Permission.WRITE_SETTINGS,
            Permission.WRITE_MACHINES,
            Permission.WRITE_CREWS,
            Permission.WRITE_FABRICATION_METHODS,
        ]
    )
    machine = await admin.post(
        f"{API}/production-machines/",
        json={"internal_name": "Mill", "vendor": "DMG", "model": "DMU"},
    )
    assert machine.status_code == 201, machine.text
    method = await admin.post(f"{API}/fabrication-methods/", json={"name": {"enGB": "Milling"}})
    assert method.status_code == 201, method.text
    worker = await create_user(username="worker", email="worker@example.com")
    crew = await admin.post(
        f"{API}/crews/",
        json={
            "name": "Milling",
            "members": [{"user_id": worker.id, "is_lead": False}],
            "fabrication_method_ids": [method.json()["id"]],
        },
    )
    assert crew.status_code == 201, crew.text
    await _seed_chain(db, machine.json()["id"])
    response = await admin.put(f"{API}/admin/settings/planning", json={"scheduler_mode": "shadow"})
    assert response.status_code == 200, response.text

    plan = await build_record_shadow_comparison(db).execute("nightly", now=NOW)

    assert plan is not None and plan.score is not None
    assert plan.score["failure_with_people"] is None
    people_terms = {
        "people_overload_minutes": 0,
        "people_overloaded_orders": 0,
        "people_waiting_orders": 0,
        "no_crew_hours_orders": 0,
    }
    for column in ("walk", "engine", "engine_with_people"):
        assert {key: plan.score[column][key] for key in people_terms} == people_terms
    read = (await admin.get(f"{API}/production-schedule/shadow-comparison")).json()["latest"]
    assert read["engine_with_people"]["people_overload_minutes"] == 0
    assert read["comparison_with_people"]["orders"] == 2
    assert read["failure_with_people"] is None


async def test_a_run_before_people_reads_without_the_third_column(
    auth_client, db: AsyncSession
) -> None:
    admin = await auth_client(permissions=[Permission.READ_SETTINGS, Permission.WRITE_SETTINGS])
    response = await admin.put(f"{API}/admin/settings/planning", json={"scheduler_mode": "shadow"})
    assert response.status_code == 200, response.text
    plan = await build_record_shadow_comparison(db).execute("nightly", now=NOW)
    assert plan is not None and plan.score is not None
    score = {
        key: value
        for key, value in plan.score.items()
        if key not in ("engine_with_people", "comparison_with_people", "failure_with_people")
    }
    await db.execute(
        update(ProductionPlanOrmModel)
        .where(ProductionPlanOrmModel.id == plan.id)
        .values(score=score, engine_version="2")
    )
    await db.commit()

    read = (await admin.get(f"{API}/production-schedule/shadow-comparison")).json()["latest"]

    assert read["engine_version"] == "2"
    assert read["engine_with_people"] is None
    assert read["comparison_with_people"] is None
    assert read["walk"].get("people_overload_minutes") is None


async def test_the_experimental_mode_cannot_be_chosen_yet(auth_client) -> None:
    admin = await auth_client(permissions=[Permission.READ_SETTINGS, Permission.WRITE_SETTINGS])

    response = await admin.put(
        f"{API}/admin/settings/planning", json={"scheduler_mode": "experimental"}
    )

    assert response.status_code == 422
    read = (await admin.get(f"{API}/production-schedule/shadow-comparison")).json()
    assert read == {"mode": "current", "latest": None}
    budget = await admin.put(
        f"{API}/admin/settings/planning", json={"engine_time_budget_seconds": 0}
    )
    assert budget.status_code == 422
