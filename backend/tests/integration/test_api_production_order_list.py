"""
The production orders list over HTTP on the throwaway SQLite file: the late
rule of the queue board's Overdue group as a sort and a filter, groupings
sorted on the server so a group stays together across pages, the list's own
filters, and the readiness the schedule walk stores, which the list filters
and groups on and which matches what a read computes.
"""

import dataclasses
import itertools
from collections.abc import Awaitable
from collections.abc import Callable
from datetime import UTC
from datetime import datetime
from datetime import time
from datetime import timedelta
from typing import Any

import httpx
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from src.bootstrap.adapters.outbound.persistence.repositories.admin_settings_repository import (
    SqlAlchemyAdminSettingsRepository,
)
from src.modules.catalogue.adapters.outbound.persistence.repositories.customer_repository import (
    SqlAlchemyCustomerRepository,
)
from src.modules.catalogue.adapters.outbound.persistence.repositories.made_item_repository.item import (
    SqlAlchemyMadeItemRepository,
)
from src.modules.catalogue.domain.entities.customer import Customer
from src.modules.catalogue.domain.entities.made_item import MadeItem
from src.modules.catalogue.domain.value_objects.customer_level import CustomerLevel
from src.modules.catalogue.domain.value_objects.step_role import StepRole
from src.modules.fulfillment.adapters.outbound.persistence.models.production_lot_model import (
    ProductionLotOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.production_order_interruption_model import (
    ProductionOrderInterruptionOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.machine_calendar_repository import (
    SqlAlchemyMachineCalendarRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.machine_downtime_repository import (
    SqlAlchemyMachineDowntimeRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.machine_pool_repository import (
    SqlAlchemyMachinePoolRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.made_item_demand_repository.allocation import (
    SqlAlchemyMadeItemAllocationRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.made_item_demand_repository.demand_item import (
    SqlAlchemyMadeItemDemandItemRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.order_repository.order_item import (
    SqlAlchemyOrderItemRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.production_lot_repository.lot import (
    SqlAlchemyProductionLotRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.production_machine_repository import (
    SqlAlchemyProductionMachineRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.production_order_repository import (
    SqlAlchemyProductionOrderRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.source_item_allocation_repository import (
    SqlAlchemySourceItemAllocationRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.source_item_demand_repository import (
    SqlAlchemySourceItemDemandRepository,
)
from src.modules.fulfillment.application.services.scheduling_context import SchedulingRepos
from src.modules.fulfillment.application.use_cases.production_schedule.recompute_machine_schedule import (
    RecomputeMachineSchedule,
)
from src.modules.fulfillment.domain.entities.admin_settings.production import (
    AdminProductionSettings,
)
from src.modules.fulfillment.domain.entities.lot_position import LotPosition
from src.modules.fulfillment.domain.entities.lot_step import LotStep
from src.modules.fulfillment.domain.entities.production_lot import ProductionLot
from src.modules.fulfillment.domain.entities.production_order import ProductionOrder
from src.modules.fulfillment.domain.value_objects.interruption_reason import InterruptionReason
from src.modules.fulfillment.domain.value_objects.lot_status import LotPositionKind
from src.modules.fulfillment.domain.value_objects.lot_status import LotPositionStatus
from src.modules.fulfillment.domain.value_objects.lot_status import LotStatus
from src.modules.fulfillment.domain.value_objects.production_status import ProductionOrderStatus
from src.modules.fulfillment.domain.value_objects.production_status import UrgencyClass
from src.modules.platform.adapters.outbound.persistence.session import SessionLocal
from src.modules.platform.adapters.outbound.persistence.unit_of_work import SqlAlchemyUnitOfWork
from src.modules.workspace.adapters.outbound.persistence.repositories.project_repository import (
    SqlAlchemyProjectRepository,
)
from src.modules.workspace.domain.entities.project import Project
from tests.integration._lot_facts import give_lot_facts
from tests.integration._production_order_facts import give_production_order_facts
from tests.integration.repository_reads._graph import NOW
from tests.integration.repository_reads._graph import TODAY
from tests.integration.repository_reads._graph import Graph
from tests.integration.repository_reads._graph import make

URL = "/api/v1/web/production-orders/"
OPEN = [("statuses", "queued"), ("statuses", "in_progress"), ("statuses", "paused")]

ClientFactory = Callable[..., Awaitable[httpx.AsyncClient]]

# Tests run in UTC, the tenant timezone when the general settings name none.
_TODAY_START = datetime.combine(TODAY, time.min, tzinfo=UTC)
_YESTERDAY = _TODAY_START - timedelta(days=1)
_TOMORROW = _TODAY_START + timedelta(days=1)

_numbers = itertools.count(1)


class _Shop:
    """Seeds production orders, each on a lot of its own with one INTERNAL
    position whose step needs a machine, and gives each the facts of its
    stored status so the drift check agrees with the seed."""

    def __init__(self, graph: Graph) -> None:
        self.graph = graph
        self.db = graph.db

    async def project(self, number: str, customer_name: str) -> Project:
        customer = await SqlAlchemyCustomerRepository(self.db).save(
            make(
                Customer,
                name=customer_name,
                vat_id=f"ATU{next(_numbers)}",
                level=CustomerLevel.A,
                creator_id=self.graph.uid,
            )
        )
        project = await SqlAlchemyProjectRepository(self.db).save(
            Project(
                id=0,
                created=NOW,
                project_number=number,
                customer_id=customer.id,
                creator_id=self.graph.uid,
            )
        )
        await self.db.commit()
        return project

    async def made_item(
        self, part_number: str, article_name: str, material: str, revision: str = "0"
    ) -> MadeItem:
        """A made item apart from the graph's own, for the item filters."""
        base = await self.graph.made_item()
        item = await SqlAlchemyMadeItemRepository(self.db).save(
            dataclasses.replace(
                base,
                id=0,
                part_number=part_number,
                revision=revision,
                article_name=article_name,
                material=material,
                pdm_file_id=1000 + next(_numbers),
            )
        )
        await self.db.commit()
        return item

    async def order(
        self,
        status: ProductionOrderStatus = ProductionOrderStatus.QUEUED,
        *,
        planned_start: datetime | None = None,
        actual_start: datetime | None = None,
        resumed_at: datetime | None = None,
        project: Project | None = None,
        priority: UrgencyClass = UrgencyClass.NORMAL,
        on_machine: bool = True,
        alteration: bool = False,
        made_item: MadeItem | None = None,
        quantity: float = 10.0,
        estimated_minutes: int = 30,
        note: str | None = None,
        sourced: bool = False,
        inspection: bool = False,
    ) -> int:
        """An order in `status`. A paused order with `resumed_at` paused and
        resumed once before its current pause. An alteration lot draws on the
        item it reworks, so its first position has input without a raw
        material demand."""
        graph = self.graph
        n = next(_numbers)
        made_item = made_item or await graph.made_item()
        project = project or await graph.project()
        lots = SqlAlchemyProductionLotRepository(self.db)
        lot = await lots.save(
            make(
                ProductionLot,
                lot_number=f"LST-{n}",
                quantity=10.0,
                status=LotStatus.PLANNED,
                priority=priority,
                creator_id=graph.uid,
                made_item_id=made_item.id,
                project_id=project.id,
                input_demand_id=None,
                source_made_item_id=made_item.id if alteration else None,
                source_item_id=(await graph.source_item()).id if sourced else None,
            )
        )
        position = await lots.save_position(
            make(
                LotPosition,
                sequence=1,
                kind=LotPositionKind.INTERNAL,
                status=LotPositionStatus.ORDERED_OR_QUEUED,
                quantity=10.0,
                quantity_completed=0.0,
                creator_id=graph.uid,
                lot_id=lot.id,
            )
        )
        await lots.save_step(
            make(
                LotStep,
                sequence=1,
                creator_id=graph.uid,
                role=StepRole.INSPECTION if inspection else StepRole.FABRICATION,
                fabrication_method_id=None if inspection else (await graph.fabrication_method()).id,
                inspection_method_id=(await graph.inspection_method()).id if inspection else None,
                lot_id=lot.id,
                position_id=position.id,
                source_process_id=(await graph.made_item_process()).id,
            )
        )
        order = await SqlAlchemyProductionOrderRepository(self.db).save(
            make(
                ProductionOrder,
                production_order_number=f"PO-LST-{n}",
                status=status,
                priority=priority,
                pinned=False,
                queue_sequence=n,
                quantity=quantity,
                quantity_completed=0.0,
                estimated_duration_minutes=estimated_minutes,
                note=note,
                planned_start=planned_start,
                planned_end=planned_start + timedelta(hours=1) if planned_start else None,
                actual_start=actual_start,
                creator_id=graph.uid,
                machine_id=(await graph.machine()).id if on_machine else None,
                lot_position_id=position.id,
            )
        )
        if resumed_at is not None:
            assert actual_start is not None
            self.db.add(
                ProductionOrderInterruptionOrmModel(
                    created=actual_start,
                    production_order_id=order.id,
                    paused_at=actual_start + timedelta(minutes=5),
                    paused_by_id=graph.uid,
                    reason=InterruptionReason.MANUAL.value,
                    resumed_at=resumed_at,
                )
            )
            self.db.add(
                ProductionOrderInterruptionOrmModel(
                    created=resumed_at,
                    production_order_id=order.id,
                    paused_at=resumed_at + timedelta(seconds=1),
                    paused_by_id=graph.uid,
                    reason=InterruptionReason.MANUAL.value,
                )
            )
            await self.db.flush()
        await give_production_order_facts(self.db, order.id)
        await give_lot_facts(self.db, lot.id, exact=False)
        await self.db.commit()
        return order.id


async def _shop(db: AsyncSession) -> _Shop:
    return _Shop(await Graph.seed(db))


async def _client(auth_client: ClientFactory) -> httpx.AsyncClient:
    """A reader apart from the graph's own user, whose name it would clash with."""
    return await auth_client(permissions=[], username="reader", email="reader@example.com")


async def _ids(client: httpx.AsyncClient, params: list[tuple[str, Any]]) -> list[int]:
    response = await client.get(URL, params=params)
    assert response.status_code == 200, response.text
    return [item["id"] for item in response.json()["items"]]


def _only(ids: list[int]) -> list[tuple[str, Any]]:
    return [("ids", i) for i in ids]


async def test_production_order_list_sorts_the_late_orders_first(
    db: AsyncSession, auth_client: ClientFactory
) -> None:
    shop = await _shop(db)
    queued_yesterday = await shop.order(planned_start=_YESTERDAY + timedelta(hours=10))
    queued_tomorrow = await shop.order(planned_start=_TOMORROW)
    queued_undated = await shop.order()
    paused_since_yesterday = await shop.order(
        ProductionOrderStatus.PAUSED,
        planned_start=_YESTERDAY + timedelta(hours=8),
        actual_start=_YESTERDAY + timedelta(hours=8),
    )
    paused_resumed_today = await shop.order(
        ProductionOrderStatus.PAUSED,
        planned_start=_YESTERDAY + timedelta(hours=9),
        actual_start=_YESTERDAY + timedelta(hours=9),
        resumed_at=_TODAY_START + timedelta(seconds=1),
    )
    running_since_yesterday = await shop.order(
        ProductionOrderStatus.IN_PROGRESS,
        planned_start=_YESTERDAY + timedelta(hours=7),
        actual_start=_YESTERDAY + timedelta(hours=7),
    )
    every = [
        queued_yesterday,
        queued_tomorrow,
        queued_undated,
        paused_since_yesterday,
        paused_resumed_today,
        running_since_yesterday,
    ]
    client = await _client(auth_client)

    by_lateness = await _ids(client, [*OPEN, *_only(every), ("order_by", "late")])
    late_only = await _ids(client, [*_only(every), ("late_only", "true"), ("order_by", "late")])

    # Late first by planned start, then the rest by planned start, undated
    # last. A running order and a paused one resumed today are not late.
    assert by_lateness == [
        paused_since_yesterday,
        queued_yesterday,
        running_since_yesterday,
        paused_resumed_today,
        queued_tomorrow,
        queued_undated,
    ]
    assert late_only == [paused_since_yesterday, queued_yesterday]


async def test_production_order_list_keeps_a_group_together_across_pages(
    db: AsyncSession, auth_client: ClientFactory
) -> None:
    shop = await _shop(db)
    first = await shop.project("P-A", "Zeta")
    second = await shop.project("P-B", "Alpha")
    a1 = await shop.order(project=first)
    b1 = await shop.order(project=second)
    a2 = await shop.order(project=first)
    client = await _client(auth_client)
    by_project = [*_only([a1, b1, a2]), ("group_by", "project")]

    page_one = await _ids(client, [*by_project, ("limit", 2)])
    page_two = await _ids(client, [*by_project, ("limit", 2), ("skip", 2)])
    by_customer = await _ids(client, [*_only([a1, b1, a2]), ("group_by", "customer")])

    # Within a group the list's own order, the queue sequence, applies.
    assert (page_one, page_two) == ([a1, a2], [b1])
    assert by_customer == [b1, a1, a2]


async def test_production_order_list_groups_by_priority_and_planned_start(
    db: AsyncSession, auth_client: ClientFactory
) -> None:
    shop = await _shop(db)
    low = await shop.order(priority=UrgencyClass.LOW, planned_start=_TOMORROW)
    critical = await shop.order(priority=UrgencyClass.CRITICAL)
    normal = await shop.order(planned_start=_YESTERDAY)
    client = await _client(auth_client)
    seeded = _only([low, critical, normal])

    by_priority = await _ids(client, [*seeded, ("group_by", "priority")])
    by_planned = await _ids(client, [*seeded, ("group_by", "planned")])

    assert by_priority == [critical, normal, low]
    assert by_planned == [normal, low, critical]


async def test_production_order_list_filters_by_customer_priority_and_machine(
    db: AsyncSession, auth_client: ClientFactory
) -> None:
    shop = await _shop(db)
    project = await shop.project("P-C", "Northwind Traders")
    theirs = await shop.order(project=project, priority=UrgencyClass.HIGH)
    ours = await shop.order(priority=UrgencyClass.HIGH, on_machine=False)
    other = await shop.order()
    machine = await shop.graph.machine()
    client = await _client(auth_client)
    seeded = _only([theirs, ours, other])

    by_customer = await _ids(client, [*seeded, ("customer", "northwind")])
    by_priority = await _ids(client, [*seeded, ("priorities", "high"), ("priorities", "critical")])
    by_machine = await _ids(client, [*seeded, ("machine_ids", machine.id)])

    assert by_customer == [theirs]
    assert by_priority == [theirs, ours]
    assert by_machine == [theirs, other]


async def test_production_order_list_filters_every_column(
    db: AsyncSession, auth_client: ClientFactory
) -> None:
    shop = await _shop(db)
    flange = await shop.made_item("FL-200", "Flange", "AlMg3")
    rework = await shop.order(
        alteration=True,
        quantity=4.0,
        estimated_minutes=120,
        note="Deburr twice",
        planned_start=_TOMORROW,
    )
    flanged = await shop.order(made_item=flange, planned_start=_YESTERDAY)
    plain = await shop.order()
    method = await shop.graph.fabrication_method()
    client = await _client(auth_client)
    seeded = _only([rework, flanged, plain])

    async def matching(*params: tuple[str, Any]) -> list[int]:
        return await _ids(client, [*seeded, *params])

    number = (await client.get(URL, params=_only([flanged]))).json()["items"][0][
        "production_order_number"
    ]
    assert await matching(("order_number", number.lower())) == [flanged]
    assert await matching(("item_part_number", "fl-2")) == [flanged]
    assert await matching(("item_article_name", "flange")) == [flanged]
    assert await matching(("material", "almg")) == [flanged]
    assert await matching(("note", "deburr")) == [rework]
    # The rework lot draws on the graph's own item, so its source cell names
    # that item's part number.
    assert await matching(("source_dimension", "M-1")) == [rework]
    assert await matching(("quantity_max", 5)) == [rework]
    assert await matching(("estimated_minutes_min", 60)) == [rework]
    assert await matching(
        ("planned_end_from", _TOMORROW.date().isoformat()),
        ("planned_end_to", _TOMORROW.date().isoformat()),
    ) == [rework]
    assert await matching(("step_fabrication_method_ids", method.id)) == [rework, flanged, plain]
    assert await matching(("step_fabrication_method_ids", method.id + 999)) == []


async def test_production_order_list_search_matches_order_lot_project_and_item(
    db: AsyncSession, auth_client: ClientFactory
) -> None:
    shop = await _shop(db)
    project = await shop.project("P-SEARCH-7", "Contoso")
    flange = await shop.made_item("FL-900", "Flange cover", "AlMg3")
    on_project = await shop.order(project=project)
    on_flange = await shop.order(made_item=flange)
    plain = await shop.order()
    client = await _client(auth_client)
    seeded = _only([on_project, on_flange, plain])

    async def found(term: str) -> list[int]:
        return sorted(await _ids(client, [*seeded, ("search", term)]))

    plain_order = (await client.get(URL, params=_only([plain]))).json()["items"][0]
    # A lot number that is no part of any order number, so a hit proves the
    # lot side of the search.
    await db.execute(
        update(ProductionLotOrmModel)
        .where(ProductionLotOrmModel.id == plain_order["lot_id"])
        .values(lot_number="LOT-SEARCH-42")
    )
    await db.commit()
    assert await found(plain_order["production_order_number"].lower()) == [plain]
    assert await found("  lot-search-42 ") == [plain]
    assert await found("p-search") == [on_project]
    assert await found("fl-9") == [on_flange]
    assert await found("COVER") == [on_flange]
    assert await found("no such thing") == []
    assert await found("   ") == sorted([on_project, on_flange, plain])


async def test_production_order_list_filters_by_source_type_and_step_method(
    db: AsyncSession, auth_client: ClientFactory
) -> None:
    shop = await _shop(db)
    sourced = await shop.order(sourced=True)
    inspected = await shop.order(inspection=True)
    milled = await shop.order()
    fabrication = await shop.graph.fabrication_method()
    inspection = await shop.graph.inspection_method()
    client = await _client(auth_client)
    seeded = _only([sourced, inspected, milled])

    by_type = await _ids(client, [*seeded, ("source_type", "s235")])
    by_inspection = await _ids(client, [*seeded, ("step_inspection_method_ids", inspection.id)])
    by_fabrication = await _ids(client, [*seeded, ("step_fabrication_method_ids", fabrication.id)])
    by_either = await _ids(
        client,
        [
            *seeded,
            ("step_fabrication_method_ids", fabrication.id),
            ("step_inspection_method_ids", inspection.id),
        ],
    )

    # The source line matches the source item's material.
    assert by_type == [sourced]
    assert by_inspection == [inspected]
    assert by_fabrication == [sourced, milled]
    # A fabrication pick and an inspection pick keep an order matching either.
    assert by_either == [sourced, inspected, milled]


async def test_production_order_list_keeps_an_item_revision_together(
    db: AsyncSession, auth_client: ClientFactory
) -> None:
    shop = await _shop(db)
    first = await shop.made_item("RV-1", "Lever", "S235", revision="A")
    second = await shop.made_item("RV-1", "Lever", "S235", revision="B")
    a1 = await shop.order(made_item=first)
    b1 = await shop.order(made_item=second)
    a2 = await shop.order(made_item=first)
    client = await _client(auth_client)

    by_item = await _ids(client, [*_only([a1, b1, a2]), ("group_by", "item")])

    # One group per part number and revision, as the list labels it.
    assert by_item == [a1, a2, b1]


async def test_production_order_list_refuses_an_inverted_range(
    auth_client: ClientFactory,
) -> None:
    client = await _client(auth_client)

    response = await client.get(URL, params={"quantity_min": 5, "quantity_max": 2})

    assert response.status_code == 422


def _recompute(session: AsyncSession) -> RecomputeMachineSchedule:
    settings = SqlAlchemyAdminSettingsRepository(session)
    return RecomputeMachineSchedule(
        repos=SchedulingRepos(
            orders=SqlAlchemyProductionOrderRepository(session),
            lots=SqlAlchemyProductionLotRepository(session),
            order_items=SqlAlchemyOrderItemRepository(session),
            source_item_demands=SqlAlchemySourceItemDemandRepository(session),
            source_item_allocations=SqlAlchemySourceItemAllocationRepository(session),
            made_item_allocations=SqlAlchemyMadeItemAllocationRepository(session),
            made_item_demands=SqlAlchemyMadeItemDemandItemRepository(session),
            settings=settings,
        ),
        machine_repo=SqlAlchemyProductionMachineRepository(session),
        calendar_repo=SqlAlchemyMachineCalendarRepository(session),
        settings_repo=settings,
        pool_repo=SqlAlchemyMachinePoolRepository(session),
        downtime_repo=SqlAlchemyMachineDowntimeRepository(session),
        uow=SqlAlchemyUnitOfWork(session),
    )


async def _walk(db: AsyncSession) -> None:
    await SqlAlchemyAdminSettingsRepository(db).save_production(
        AdminProductionSettings(
            id=1,
            production_order_number_format="PON-{seq:05d}",
            default_weekly_hours={0: 480, 1: 480, 2: 480, 3: 480, 4: 480, 5: 0, 6: 0},
            default_external_lead_days=0,
            response_time_days=0,
            require_qa=False,
        )
    )
    await db.commit()
    async with SessionLocal() as session:
        await _recompute(session).execute_all()


async def test_production_order_list_reads_the_readiness_the_walk_stored(
    db: AsyncSession, auth_client: ClientFactory
) -> None:
    shop = await _shop(db)
    ready = await shop.order(alteration=True)
    # A first position without a raw material demand has no input yet.
    waiting = await shop.order()
    running = await shop.order(ProductionOrderStatus.IN_PROGRESS, actual_start=NOW)
    seeded = _only([ready, waiting, running])
    client = await _client(auth_client)
    before = (await client.get(URL, params=seeded)).json()["items"]

    await _walk(db)

    response = await client.get(URL, params=seeded)
    assert response.status_code == 200, response.text
    stored = {item["id"]: item["ready_to_start"] for item in response.json()["items"]}
    computed = {item["id"]: item["can_start"] for item in response.json()["items"]}
    hidden = await _ids(client, [*seeded, ("hide_not_ready", "true")])
    by_state = await _ids(
        client, [*seeded, ("ready_states", "running"), ("ready_states", "not_ready")]
    )
    by_readiness = await _ids(client, [*seeded, ("group_by", "ready")])

    assert all(item["ready_to_start"] is False for item in before)
    assert stored == {ready: True, waiting: False, running: False}
    # The stored value agrees with the one a read computes.
    assert stored == computed
    assert hidden == [ready, running]
    assert by_state == [waiting, running]
    assert by_readiness == [running, ready, waiting]


async def test_production_order_list_refuses_an_unknown_grouping(
    auth_client: ClientFactory,
) -> None:
    client = await _client(auth_client)

    response = await client.get(URL, params={"group_by": "colour"})

    assert response.status_code == 422
