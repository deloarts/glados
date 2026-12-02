"""
Learned estimates over the real repositories on SQLite: the sample sync
writes a sample for a completed order, supersedes it when a reversal sends
the order back to work and writes it again from a later assessment; the
routes read the report, a lot's and an order's learned value and a project's
time against what was sold; a position takes its expected complexity and a
project its QA budget. The orders are seeded with the stored status and
times the sync reads, so the lifecycle drift check is waived.
"""

from datetime import UTC
from datetime import date
from datetime import datetime

import pytest
from sqlalchemy import select
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.fulfillment.adapters.inbound.api.deps.learning import (
    build_sync_learned_estimate_samples,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.learned_estimate_sample_model import (
    LearnedEstimateSampleOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.lot_step_model import (
    LotStepOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.manufacturing_assessment_model import (
    ManufacturingAssessmentOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.production_order_completion_model import (
    ProductionOrderCompletionOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.production_order_model import (
    ProductionOrderOrmModel,
)
from src.modules.platform.domain.value_objects.permission import Permission
from tests.integration import _lifecycle_seed as seed

API = "/api/v1/web"
START = datetime(2026, 3, 2, 8, 0, tzinfo=UTC)
END = datetime(2026, 3, 2, 10, 0, tzinfo=UTC)

pytestmark = pytest.mark.usefixtures("allow_lifecycle_drift")


async def _method(client) -> int:
    response = await client.post(f"{API}/fabrication-methods/", json={"name": {"enGB": "Milling"}})
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def _completed(db: AsyncSession, method_id: int, project_id: int = 1) -> tuple[int, int, int]:
    lot = await seed.lot(db, "in_progress", project_id=project_id)
    position = await seed.position(db, lot, "internal", "in_progress")
    await seed.add(
        db,
        LotStepOrmModel(
            created=START,
            sequence=1,
            creator_id=1,
            fabrication_method_id=method_id,
            lot_id=lot.id,
            position_id=position.id,
            estimated_setup_minutes=10,
            estimated_minutes_per_piece=2.0,
        ),
    )
    order = await seed.production_order(
        db,
        position,
        "completed",
        quantity_completed=10.0,
        estimated_duration_minutes=30,
        actual_start=START,
        actual_end=END,
        first_started_operator_id=1,
    )
    await seed.add(
        db,
        ProductionOrderCompletionOrmModel(
            created=END,
            production_order_id=order.id,
            quantity=10.0,
            quantity_accepted=10.0,
            quantity_rejected=0.0,
            completion_date=date(2026, 3, 2),
            operator_id=1,
            recorded_by_id=1,
        ),
    )
    await db.commit()
    return lot.id, position.id, order.id


async def _assess(db: AsyncSession, order_id: int, minutes: float, at: datetime) -> None:
    await seed.add(
        db,
        ManufacturingAssessmentOrmModel(
            created=at,
            production_order_id=order_id,
            operator_id=1,
            actual_minutes_per_piece=minutes,
            actual_setup_minutes=10,
            complexity="normal",
        ),
    )
    await db.commit()


async def _samples(db: AsyncSession, order_id: int) -> list[LearnedEstimateSampleOrmModel]:
    rows = await db.scalars(
        select(LearnedEstimateSampleOrmModel)
        .where(LearnedEstimateSampleOrmModel.production_order_id == order_id)
        .order_by(LearnedEstimateSampleOrmModel.id)
        .execution_options(populate_existing=True)
    )
    return list(rows)


async def test_the_sync_samples_supersedes_on_reversal_and_resamples_a_new_assessment(
    auth_client, db: AsyncSession
) -> None:
    client = await auth_client(permissions=[Permission.WRITE_FABRICATION_METHODS])
    _lot, _position, order_id = await _completed(db, await _method(client))

    assert await build_sync_learned_estimate_samples(db).execute() == 1
    first = await _samples(db, order_id)
    assert [(s.source, s.superseded_at) for s in first] == [("intervals", None)]
    assert first[0].actual_total_minutes == pytest.approx(120.0)
    assert first[0].method_keys[0].startswith("f")
    assert await build_sync_learned_estimate_samples(db).execute() == 0

    await db.execute(
        update(ProductionOrderOrmModel)
        .where(ProductionOrderOrmModel.id == order_id)
        .values(status="in_progress")
    )
    await db.commit()
    await build_sync_learned_estimate_samples(db).execute()
    assert all(s.superseded_at is not None for s in await _samples(db, order_id))

    await db.execute(
        update(ProductionOrderOrmModel)
        .where(ProductionOrderOrmModel.id == order_id)
        .values(status="completed")
    )
    await db.commit()
    assert await build_sync_learned_estimate_samples(db).execute() == 1
    await _assess(db, order_id, 3.0, datetime.now(UTC))
    assert await build_sync_learned_estimate_samples(db).execute() == 1
    active = [s for s in await _samples(db, order_id) if s.superseded_at is None]
    assert [(s.source, s.actual_total_minutes) for s in active] == [("assessment", 40.0)]


async def test_the_routes_read_the_learned_values_and_the_time_against_sold(
    auth_client, db: AsyncSession
) -> None:
    client = await auth_client(
        permissions=[
            Permission.WRITE_FABRICATION_METHODS,
            Permission.WRITE_PROJECTS,
            Permission.WRITE_LOTS,
        ]
    )
    project = await client.post(
        f"{API}/projects/",
        json={"project_number": "J-L1", "production_time_budget": 600, "qa_time_budget": 90},
    )
    assert project.status_code == 201, project.text
    assert project.json()["qa_time_budget"] == 90
    project_id = project.json()["id"]
    method_id = await _method(client)
    for _ in range(3):
        _lot, _position, order_id = await _completed(db, method_id, project_id)
        await _assess(db, order_id, 4.0, END)
    await build_sync_learned_estimate_samples(db).execute()

    report = (await client.get(f"{API}/learned-estimates/report")).json()
    assert report["mode"] == "show_only"
    assert report["samples"] == 3
    glados = next(s for s in report["sources"] if s["source"] == "glados")
    # 10 setup + 4 min per piece against 10 + 2 per piece: 50 / 30, sent
    # rounded to four decimals.
    assert glados["factor"] == 1.6667

    lot_id, position_id, order_id = await _completed(db, method_id, project_id)
    lot = (await client.get(f"{API}/learned-estimates/lots/{lot_id}")).json()
    estimate = lot["positions"][0]["estimate"]
    assert lot["positions"][0]["lot_position_id"] == position_id
    assert estimate["level"] == "methods"
    assert estimate["learned_minutes"] == pytest.approx(50.0)
    order = (await client.get(f"{API}/learned-estimates/orders/{order_id}")).json()
    assert order["estimate"]["learned_minutes"] == pytest.approx(50.0)

    sold = (await client.get(f"{API}/learned-estimates/projects/{project_id}")).json()
    assert sold["production_minutes"] == pytest.approx(150.0)
    assert sold["production_budget_minutes"] == 600
    assert sold["qa_budget_minutes"] == 90
    assert sold["completed_orders"] == 3

    response = await client.put(
        f"{API}/production-lots/{lot_id}/positions/{position_id}/expected-complexity",
        json={"expected_complexity": "very"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["expected_complexity"] == "very"


async def test_learning_off_returns_only_the_mode_and_complexity_needs_write_lots(
    auth_client, db: AsyncSession
) -> None:
    admin = await auth_client(
        permissions=[
            Permission.READ_SETTINGS,
            Permission.WRITE_SETTINGS,
            Permission.WRITE_FABRICATION_METHODS,
        ]
    )
    response = await admin.put(f"{API}/admin/settings/planning", json={"learning_mode": "off"})
    assert response.status_code == 200, response.text
    assert response.json()["learning_mode"] == "off"
    lot_id, position_id, _order = await _completed(db, await _method(admin))

    assert (await admin.get(f"{API}/learned-estimates/lots/{lot_id}")).json() == {
        "mode": "off",
        "positions": [],
    }
    reader = await auth_client(username="reader", email="reader@example.com")
    refused = await reader.put(
        f"{API}/production-lots/{lot_id}/positions/{position_id}/expected-complexity",
        json={"expected_complexity": "low"},
    )
    assert refused.status_code == 403
