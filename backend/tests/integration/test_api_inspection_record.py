"""
The record of an inspection through the API: who may change it, and what of
it can no longer be changed once a result is booked. Each refusal answers
with its own code, which the frontend turns into the reason it shows.
"""

import dataclasses
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.catalogue.adapters.outbound.persistence.models.inspection_method_model import (
    InspectionMethodOrmModel,
)
from src.modules.catalogue.adapters.outbound.persistence.repositories.inspection_method_repository import (
    SqlAlchemyInspectionMethodRepository,
)
from src.modules.catalogue.domain.entities.inspection_method import InspectionMethod
from src.modules.fulfillment.adapters.outbound.persistence.models.lot_event_model import (
    LotEventOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.lot_step_model import (
    LotStepOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.production_lot_model import (
    ProductionLotOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.order_file_repository import (
    SqlAlchemyOrderFileRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.order_repository.order import (
    SqlAlchemyOrderRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.production_order_file_repository import (
    SqlAlchemyProductionOrderFileRepository,
)
from src.modules.fulfillment.domain.entities.order_file import OrderFile
from src.modules.fulfillment.domain.entities.production_order_file import ProductionOrderFile
from src.modules.fulfillment.domain.value_objects.order_file_category import OrderFileCategory
from src.modules.fulfillment.domain.value_objects.production_order_file_category import (
    ProductionOrderFileCategory,
)
from src.modules.platform.const import API_WEB
from src.modules.platform.domain.value_objects.localized_text import LocalizedText
from src.modules.platform.domain.value_objects.permission import Permission
from tests.integration._edit_versions import lot_version
from tests.integration._tenant_day import tenant_today
from tests.integration.repository_reads._graph import Graph
from tests.integration.repository_reads._graph import file_fields
from tests.integration.repository_reads._graph import make
from tests.integration.test_api_production_order_reconciled import _seed_production_settings  # noqa: F401
from tests.integration.test_completion_inspection_rejects import _seed_inspection_order

ORDERS = f"{API_WEB}/production-orders"
LOTS = f"{API_WEB}/production-lots"
PURCHASE_ORDERS = f"{API_WEB}/orders"

INSPECTOR = [
    Permission.WRITE_PRODUCTION_ORDERS,
    Permission.WRITE_INSPECTIONS,
    Permission.MANAGE_PRODUCTION_ORDERS,
    Permission.WRITE_LOTS,
]


@dataclasses.dataclass
class _Inspection:
    graph: Graph
    db: AsyncSession
    position_id: int
    order_id: int
    lot_id: int
    client: Any

    async def report(self) -> int:
        saved = await SqlAlchemyProductionOrderFileRepository(self.db).save(
            make(
                ProductionOrderFile,
                production_order_id=self.order_id,
                category=ProductionOrderFileCategory.MEASUREMENT_REPORT,
                uploaded_by_user_id=self.graph.uid,
                **file_fields("report"),
            )
        )
        await self.db.commit()
        return saved.id

    async def book(self, quantity: float = 4.0, **split: Any) -> Any:
        return await self.client.post(
            f"{ORDERS}/{self.order_id}/completions",
            json={
                "quantity": quantity,
                "completion_date": tenant_today().isoformat(),
                **split,
            },
        )

    async def delete_report(self, file_id: int) -> Any:
        return await self.client.delete(f"{ORDERS}/{self.order_id}/files/{file_id}")


@pytest.fixture
async def inspection(db: AsyncSession, auth_client: Any) -> _Inspection:
    """A running inspection order of 10 whose method requires evidence."""
    graph, position_id, order_id = await _seed_inspection_order(db)
    await db.execute(update(InspectionMethodOrmModel).values(requires_evidence=True))
    await db.commit()
    client = await auth_client(username="lead", email="lead@example.com", permissions=INSPECTOR)
    lot = await graph.lot()
    return _Inspection(graph, db, position_id, order_id, lot.id, client)


async def test_the_last_report_of_a_booked_inspection_stays_and_a_spare_one_may_go(
    inspection: _Inspection,
) -> None:
    first = await inspection.report()
    booked = await inspection.book()
    assert booked.status_code in (200, 201), booked.text

    refused = await inspection.delete_report(first)
    second = await inspection.report()
    deleted = await inspection.delete_report(first)
    last = await inspection.delete_report(second)

    assert refused.status_code == 409, refused.text
    assert refused.json()["code"] == "LastMeasurementReportError"
    assert deleted.status_code == 204, deleted.text
    assert last.status_code == 409, last.text
    events = (
        await inspection.db.scalars(
            select(LotEventOrmModel).where(LotEventOrmModel.event_type == "evidence_file_deleted")
        )
    ).all()
    assert [(e.lot_id, e.payload["file_id"]) for e in events] == [(inspection.lot_id, first)]


async def test_the_method_of_a_booked_inspection_is_fixed_on_both_routes(
    inspection: _Inspection,
) -> None:
    await inspection.report()
    booked = await inspection.book()
    assert booked.status_code in (200, 201), booked.text
    other = await inspection.client.get(f"{LOTS}/{inspection.lot_id}")
    assert other.status_code == 200, other.text
    steps = [
        [
            {
                "id": step["id"],
                "role": step["role"],
                "fabrication_method_id": step["fabrication_method_id"],
                "inspection_method_id": step["inspection_method_id"],
                "note": step["note"],
                "estimated_setup_minutes": step["estimated_setup_minutes"],
                "estimated_minutes_per_piece": step["estimated_minutes_per_piece"],
            }
            for step in position["steps"]
        ]
        for position in other.json()["positions"]
    ]
    [qa] = [s for group in steps for s in group if s["role"] == "inspection"]
    second = await SqlAlchemyInspectionMethodRepository(inspection.db).save(
        make(
            InspectionMethod,
            name=LocalizedText({"enGB": "CMM"}),
            creator_id=inspection.graph.uid,
        )
    )
    await inspection.db.commit()

    same = await inspection.client.put(
        f"{LOTS}/{inspection.lot_id}/structure",
        json={
            "positions": [{"steps": g} for g in steps],
            "expected_edit_version": await lot_version(inspection.client, inspection.lot_id),
        },
    )
    step_id = qa.pop("id")
    qa["inspection_method_id"] = second.id
    by_step = await inspection.client.patch(f"{LOTS}/{inspection.lot_id}/steps/{step_id}", json=qa)
    qa["id"] = step_id
    by_structure = await inspection.client.put(
        f"{LOTS}/{inspection.lot_id}/structure",
        json={
            "positions": [{"steps": g} for g in steps],
            "expected_edit_version": await lot_version(inspection.client, inspection.lot_id),
        },
    )

    assert same.status_code == 200, same.text
    for response in (by_step, by_structure):
        assert response.status_code == 409, response.text
        assert response.json()["code"] == "InspectionMethodLockedError"
    stored = await inspection.db.scalar(
        select(LotStepOrmModel.inspection_method_id).where(LotStepOrmModel.id == step_id)
    )
    assert stored != second.id


async def test_an_account_without_the_permission_cannot_scrap_or_reverse_there(
    inspection: _Inspection, auth_client: Any
) -> None:
    await inspection.report()
    booked = await inspection.book()
    assert booked.status_code in (200, 201), booked.text
    completion_id = booked.json()["completions"][0]["id"]
    planner = await auth_client(
        username="planner",
        email="planner@example.com",
        permissions=[p for p in INSPECTOR if p != Permission.WRITE_INSPECTIONS],
    )
    lot = (await planner.get(f"{LOTS}/{inspection.lot_id}")).json()
    order = (await planner.get(f"{ORDERS}/{inspection.order_id}")).json()

    scrap = {
        "quantity": 1.0,
        "reason": "other",
        "create_replacement": False,
        "expected_edit_version": order["edit_version"],
        "expected_lot_edit_version": lot["edit_version"],
    }
    by_order = await planner.post(f"{ORDERS}/{inspection.order_id}/scrap", json=scrap)
    by_lot = await planner.post(
        f"{LOTS}/{inspection.lot_id}/scrap",
        json={
            **scrap,
            "position_id": inspection.position_id,
            "production_order_id": inspection.order_id,
            "expected_edit_version": lot["edit_version"],
            "expected_order_edit_version": order["edit_version"],
        },
    )
    reversal = f"{ORDERS}/{inspection.order_id}/completions/{completion_id}/reverse"
    reversed_ = await planner.post(reversal, json={"reason": "Miscounted"})

    for response in (by_order, by_lot, reversed_):
        assert response.status_code == 403, response.text
        assert response.json()["code"] == "InspectionPermissionRequiredError"

    allowed = await inspection.client.post(reversal, json={"reason": "Miscounted"})
    assert allowed.status_code == 200, allowed.text
    assert allowed.json()["quantity_completed"] == 0.0


async def test_follow_up_lots_of_an_inspection_inherit_priority_and_due_date(
    inspection: _Inspection,
) -> None:
    due = tenant_today()
    await inspection.db.execute(
        update(ProductionLotOrmModel).values(priority="high", required_delivery_date=due)
    )
    await inspection.db.commit()
    await inspection.report()

    booked = await inspection.book(
        quantity_accepted=2.0,
        quantity_rejected=2.0,
        quantity_rework=1.0,
        quantity_scrap=1.0,
        reject_reason="out_of_tolerance",
    )

    assert booked.status_code in (200, 201), booked.text
    created = {c["disposition"]: c["id"] for c in booked.json()["created_lots"]}
    assert set(created) == {"rework", "replacement"}
    lots = (
        await inspection.db.scalars(
            select(ProductionLotOrmModel).where(ProductionLotOrmModel.id.in_(created.values()))
        )
    ).all()
    assert [(lot.priority, lot.required_delivery_date) for lot in lots] == [("high", due)] * 2


async def test_follow_up_lots_of_a_lot_without_a_date_have_none(inspection: _Inspection) -> None:
    await inspection.db.execute(update(ProductionLotOrmModel).values(required_delivery_date=None))
    await inspection.db.commit()
    await inspection.report()

    booked = await inspection.book(
        quantity_accepted=3.0,
        quantity_rejected=1.0,
        quantity_rework=1.0,
        quantity_scrap=0.0,
        reject_reason="out_of_tolerance",
    )

    [created] = booked.json()["created_lots"]
    lot = await inspection.db.get(ProductionLotOrmModel, created["id"])
    assert lot is not None and lot.required_delivery_date is None


async def _order_file(graph: Graph, delivery_id: int | None = None) -> OrderFile:
    order = await graph.order()
    saved = await SqlAlchemyOrderFileRepository(graph.db).save(
        make(
            OrderFile,
            order_id=order.id,
            category=OrderFileCategory.PICTURE,
            uploaded_by_user_id=graph.uid,
            delivery_id=delivery_id,
            **file_fields("order"),
        )
    )
    await graph.db.commit()
    return saved


async def test_an_order_read_before_a_file_delete_still_saves(
    db: AsyncSession, auth_client: Any
) -> None:
    """A buyer with the order open does not run into a conflict because a
    receiver deleted a picture of one of its deliveries meanwhile."""
    graph = await Graph.seed(db)
    delivery = await graph.delivery()
    picture = await _order_file(graph, delivery.id)
    buyer = await auth_client(
        username="buyer",
        email="buyer@example.com",
        permissions=[Permission.WRITE_ORDERS, Permission.MANAGE_ORDERS],
    )
    receiver = await auth_client(
        username="receiver",
        email="receiver@example.com",
        permissions=[Permission.RECEIVE_DELIVERIES],
    )
    url = f"{PURCHASE_ORDERS}/{picture.order_id}"
    opened = (await buyer.get(url)).json()

    deleted = await receiver.delete(f"{url}/files/{picture.id}")
    saved = await buyer.put(
        url, json={"note": "Call before", "expected_edit_version": opened["edit_version"]}
    )

    assert deleted.status_code == 204, deleted.text
    assert saved.status_code == 200, saved.text
    after = (await buyer.get(url)).json()
    assert after["note"] == "Call before"
    stored = await SqlAlchemyOrderRepository(db).get_by_id(picture.order_id)
    assert stored is not None
    assert any(
        f"Picture '{picture.file_name}' of delivery #{delivery.id} deleted." in line
        for line in stored.changes
    )
