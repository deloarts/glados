"""
Pins that the QA worklist reads its lots in one batch. The worklist used to
load every lot on its own and then load them all again for the conflicts,
so one request ran thousands of statements on a real shop. The test seeds
the same tasks at two sizes and expects the same statement count for both,
so a lookup issued once per task instead of once per request fails it.
"""

from datetime import date

from src.bootstrap.adapters.outbound.persistence.repositories.admin_settings_repository import (
    SqlAlchemyAdminSettingsRepository,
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
from src.modules.fulfillment.adapters.outbound.persistence.repositories.production_order_file_repository import (
    SqlAlchemyProductionOrderFileRepository,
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
from src.modules.fulfillment.application.use_cases.production_order.get_qa_tasks import GetQaTasks
from src.modules.fulfillment.application.use_cases.production_order.get_qa_tasks import (
    QaTaskFilterDto,
)
from tests.integration.test_qa_task_filters import _make_inspection_method
from tests.integration.test_qa_task_filters import _make_task


def _use_case(db) -> GetQaTasks:
    return GetQaTasks(
        order_repo=SqlAlchemyProductionOrderRepository(db),
        lot_repo=SqlAlchemyProductionLotRepository(db),
        machine_repo=SqlAlchemyProductionMachineRepository(db),
        file_repo=SqlAlchemyProductionOrderFileRepository(db),
        repos=SchedulingRepos(
            orders=SqlAlchemyProductionOrderRepository(db),
            lots=SqlAlchemyProductionLotRepository(db),
            order_items=SqlAlchemyOrderItemRepository(db),
            source_item_demands=SqlAlchemySourceItemDemandRepository(db),
            source_item_allocations=SqlAlchemySourceItemAllocationRepository(db),
            made_item_allocations=SqlAlchemyMadeItemAllocationRepository(db),
            made_item_demands=SqlAlchemyMadeItemDemandItemRepository(db),
            settings=SqlAlchemyAdminSettingsRepository(db),
        ),
    )


async def _statements_for(
    db, query_counter, creator_id: int, method_id: int, start: int, count: int
) -> int:
    for n in range(start, start + count):
        await _make_task(
            db,
            creator_id,
            method_id=method_id,
            lot_number=f"LN-26-{n:05d}",
            project_number=f"P26{n:03d}",
            part_number=f"TN-26-{n:05d}",
            article_name="Shaft",
        )
    db.expunge_all()
    with query_counter() as statements:
        total, _ = await _use_case(db).execute(
            QaTaskFilterDto(include_future=True), today=date(2026, 1, 1)
        )
    assert total == start + count - 1
    return len(statements)


async def test_qa_worklist_statement_count_does_not_grow_with_tasks(db, create_user, query_counter):
    user = await create_user()
    method = await _make_inspection_method(db, user.id, "Visual")
    few = await _statements_for(db, query_counter, user.id, method.id, start=1, count=2)
    many = await _statements_for(db, query_counter, user.id, method.id, start=3, count=4)
    assert many == few
