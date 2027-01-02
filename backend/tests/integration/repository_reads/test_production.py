"""
Read scenarios for production lots, production orders and the machines
they run on. See the package docstring for how the scenarios work.
"""

from dataclasses import replace
from datetime import UTC
from datetime import datetime
from datetime import timedelta
from typing import Any

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.fulfillment.adapters.outbound.persistence.models.production_lot_model import (
    ProductionLotOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.production_order_cost_model import (
    ProductionOrderCostOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.cost_rate_repository import (
    SqlAlchemyCostRateRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.crew_repository import (
    SqlAlchemyCrewRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.crew_repository import (
    SqlAlchemyShiftRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.engineering_time_repository import (
    SqlAlchemyEngineeringTimeRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.learned_estimate_sample_repository import (
    SqlAlchemyLearnedEstimateSampleRepository,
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
from src.modules.fulfillment.adapters.outbound.persistence.repositories.manufacturing_assessment_repository import (
    SqlAlchemyManufacturingAssessmentRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.person_planning_repository import (
    SqlAlchemyPersonPlanningRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.production_lot_repository.lot import (
    SqlAlchemyProductionLotRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.production_machine_repository import (
    SqlAlchemyProductionMachineRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.production_order_cost_repository import (
    SqlAlchemyProductionOrderCostRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.production_order_file_repository import (
    SqlAlchemyProductionOrderFileRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.production_order_repository import (
    SqlAlchemyProductionOrderInterruptionRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.production_order_repository import (
    SqlAlchemyProductionOrderRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.production_plan_repository import (
    SqlAlchemyProductionPlanRepository,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.promise_status_repository import (
    SqlAlchemyPromiseStatusRepository,
)
from src.modules.fulfillment.domain.entities.cost_rate import CostRate
from src.modules.fulfillment.domain.entities.crew import Crew
from src.modules.fulfillment.domain.entities.crew import CrewMember
from src.modules.fulfillment.domain.entities.engineering_time import EngineeringTime
from src.modules.fulfillment.domain.entities.learned_estimate_sample import LearnedEstimateSample
from src.modules.fulfillment.domain.entities.learned_estimate_sample import SampleEstimates
from src.modules.fulfillment.domain.entities.machine_calendar_exception import (
    MachineCalendarException,
)
from src.modules.fulfillment.domain.entities.machine_downtime import MachineDowntime
from src.modules.fulfillment.domain.entities.machine_planning import MachinePlanning
from src.modules.fulfillment.domain.entities.machine_working_hours import MachineWorkingHours
from src.modules.fulfillment.domain.entities.manufacturing_assessment import ManufacturingAssessment
from src.modules.fulfillment.domain.entities.person_planning import PersonAbsence
from src.modules.fulfillment.domain.entities.person_planning import PersonPlanning
from src.modules.fulfillment.domain.entities.person_planning import PersonShiftException
from src.modules.fulfillment.domain.entities.production_order_cost import CostTerms
from src.modules.fulfillment.domain.entities.production_order_cost import ProductionOrderCost
from src.modules.fulfillment.domain.entities.production_order_file import ProductionOrderFile
from src.modules.fulfillment.domain.entities.production_plan import ProductionPlan
from src.modules.fulfillment.domain.entities.production_plan import ProductionPlanEntry
from src.modules.fulfillment.domain.entities.production_plan import ProductionPlanLot
from src.modules.fulfillment.domain.entities.promise_status import LotPromiseStatus
from src.modules.fulfillment.domain.entities.promise_status import ProjectPromiseStatus
from src.modules.fulfillment.domain.entities.shift import Shift
from src.modules.fulfillment.domain.services.production_order_cost_rules import build_cost
from src.modules.fulfillment.domain.value_objects.cost_rate_kind import CostRateKind
from src.modules.fulfillment.domain.value_objects.engineering_time_source import (
    EngineeringTimeSource,
)
from src.modules.fulfillment.domain.value_objects.learning import SampleSource
from src.modules.fulfillment.domain.value_objects.lot_status import LotStatus
from src.modules.fulfillment.domain.value_objects.machine_downtime_reason import (
    MachineDowntimeReason,
)
from src.modules.fulfillment.domain.value_objects.plan_kind import PlanKind
from src.modules.fulfillment.domain.value_objects.plan_kind import PlanStatus
from src.modules.fulfillment.domain.value_objects.production_order_file_category import (
    ProductionOrderFileCategory,
)
from src.modules.fulfillment.domain.value_objects.production_status import ComplexityClass
from src.modules.fulfillment.domain.value_objects.promise_status import PromiseReason
from src.modules.fulfillment.domain.value_objects.promise_status import PromiseStatus
from src.modules.fulfillment.ports.outbound.repositories.crew_repository import CrewFilterDto
from src.modules.fulfillment.ports.outbound.repositories.crew_repository import ShiftFilterDto
from src.modules.fulfillment.ports.outbound.repositories.machine_downtime_repository import (
    MachineDowntimeFilterDto,
)
from src.modules.fulfillment.ports.outbound.repositories.machine_pool_repository import (
    MachinePoolFilterDto,
)
from src.modules.fulfillment.ports.outbound.repositories.production_lot_repository import (
    ExternalWorkFilterDto,
)
from src.modules.fulfillment.ports.outbound.repositories.production_lot_repository import (
    LotFilterDto,
)
from src.modules.fulfillment.ports.outbound.repositories.production_machine_repository import (
    ProductionMachineFilterDto,
)
from src.modules.fulfillment.ports.outbound.repositories.production_order_cost_repository import (
    CostScope,
)
from src.modules.fulfillment.ports.outbound.repositories.production_order_repository import (
    ProductionOrderFilterDto,
)
from src.modules.platform.domain.entities.tenant_holiday import TenantHoliday
from src.modules.platform.domain.value_objects.holiday_category import HolidayCategory
from tests.integration.repository_reads._graph import NOW
from tests.integration.repository_reads._graph import TODAY
from tests.integration.repository_reads._graph import Graph
from tests.integration.repository_reads._graph import file_fields
from tests.integration.repository_reads._graph import make
from tests.integration.repository_reads._harness import Scenarios

SCENARIOS = Scenarios()


@SCENARIOS.register(SqlAlchemyProductionLotRepository)
async def _lots(g: Graph, r: Any) -> None:
    lot = await g.full_lot()
    internal = await g.internal_position()
    demand = await g.source_demand()
    await r.get_by_id(lot.id)
    await r.get_by_public_id(lot.public_id)
    await r.get_by_id_for_update(lot.id)
    await r.get_by_ids([lot.id])
    await r.get_by_ids([lot.id], facts_only=True)
    await r.get_ids_after(0, 10)
    await r.get_ids_with_external_work()
    await r.get_external_work_page(ExternalWorkFilterDto(today=TODAY))
    forced = await r.get_by_id(lot.id)
    forced.force_completed_at = datetime(2026, 2, 1, tzinfo=UTC)
    await r.save(forced)
    await r.get_force_completed_since(datetime(2026, 1, 1, tzinfo=UTC))
    await r.get_unreleased_open()
    forced.force_completed_at = None
    await r.save(forced)
    await r.get_multi(LotFilterDto())
    await r.maybe_empty.get_multi(LotFilterDto(todo_horizon=TODAY))
    await r.count_by_status()
    await r.get_todo_rows(TODAY, [lot.id])
    await r.get_by_project_id(lot.project_id)
    await r.get_by_made_item_id(lot.made_item_id)
    await r.get_events(lot.id)
    await r.get_position_by_id(internal.id)
    positions = await r.get_positions(lot.id)
    await r.get_positions_by_ids([p.id for p in positions])
    # Plain ids, no mapper: the graph puts no position on a quote request.
    await r.maybe_empty.get_quote_request_ids_of_positions([p.id for p in positions])
    await r.get_provisions(internal.id)
    steps = await r.get_steps(lot.id)
    await r.get_step_by_id(steps[0].id)
    await r.maybe_empty.get_raw_material_arrived_quantities([demand.id])
    await r.maybe_empty.get_materials([lot.id])
    await r.get_material_covers([lot])
    await r.maybe_empty.get_ids_with_shared_first_position()
    await r.next_lot_number("L-{seq}")


@SCENARIOS.register(SqlAlchemyProductionOrderRepository)
async def _production_orders(g: Graph, r: Any) -> None:
    await g.full_lot()
    order = await g.production_order()
    completion = await g.completion()
    machine_id = order.machine_id
    assert machine_id is not None
    await r.get_by_id(order.id)
    await r.get_by_id_for_update(order.id)
    await r.get_by_ids([order.id])
    await r.get_multi(ProductionOrderFilterDto())
    await r.get_all_non_terminal()
    await r.get_active_by_machine_ids([machine_id])
    await r.count_live_by_machine_ids([machine_id])
    await r.get_by_lot_position_id(order.lot_position_id)
    await r.get_by_lot_position_ids([order.lot_position_id])
    await r.get_by_lot_position_ids([order.lot_position_id], facts_only=True)
    await r.get_by_machine_id(machine_id)
    await r.get_live_by_machine_ids([machine_id])
    await r.get_completion_by_id(completion.id)
    await r.get_completions(order.id)
    await r.next_production_order_number("PO-{seq}")
    await r.next_queue_sequence(machine_id)


@SCENARIOS.register(SqlAlchemyProductionOrderInterruptionRepository)
async def _interruptions(g: Graph, r: Any) -> None:
    interruption = await g.interruption()
    await r.get_by_order_ids([interruption.production_order_id])
    await r.sum_minutes_by_order_ids([interruption.production_order_id])


@SCENARIOS.register(SqlAlchemyProductionPlanRepository)
async def _plans(g: Graph, r: Any) -> None:
    order = await g.production_order()
    plan = ProductionPlan(
        id=0,
        kind=PlanKind.BASELINE,
        engine="forward_walk",
        engine_version="1",
        plan_day=TODAY,
        created=NOW,
        status=PlanStatus.RECORDED,
        entries=[
            ProductionPlanEntry(
                id=0,
                production_order_id=order.id,
                lot_position_id=order.lot_position_id,
                lot_id=order.lot_id,
                position_sequence=1,
                production_order_number=order.production_order_number,
                machine_id=order.machine_id,
                machine_pool_id=order.machine_pool_id,
                queue_sequence=order.queue_sequence,
                planned_start=NOW,
                planned_end=NOW,
                duration_minutes=30,
            )
        ],
        lots=[
            ProductionPlanLot(
                id=0,
                lot_id=order.lot_id,
                lot_number=order.lot_number,
                target_date=TODAY,
                planned_finish=NOW,
            )
        ],
    )
    await r.add(plan)
    await r.add(replace(plan, kind=PlanKind.COMMITTED))
    await g.db.commit()
    await r.last_commits()
    await r.get_by_day(PlanKind.BASELINE, TODAY)
    await r.exists_for(PlanKind.BASELINE, TODAY)
    await r.get_latest(PlanKind.BASELINE)


@SCENARIOS.register(SqlAlchemyProductionMachineRepository)
async def _machines(g: Graph, r: Any) -> None:
    machine = await g.machine()
    await g.machine_pool()
    await r.get_all()
    await r.get_by_id(machine.id)
    await r.get_by_ids([machine.id])
    await r.get_multi(ProductionMachineFilterDto())
    await r.get_list_order()
    await r.next_sort_order()


@SCENARIOS.register(SqlAlchemyMachinePoolRepository)
async def _pools(g: Graph, r: Any) -> None:
    pool = await g.machine_pool()
    await r.get_all()
    await r.get_by_id(pool.id)
    await r.get_by_ids([pool.id])
    await r.get_multi(MachinePoolFilterDto())
    await r.get_list_order()
    await r.next_sort_order()


@SCENARIOS.register(SqlAlchemyPromiseStatusRepository)
async def _promises(g: Graph, r: Any) -> None:
    lot = await g.lot()
    project = await g.project()
    common: dict[str, Any] = {
        "status": PromiseStatus.RED,
        "reason": PromiseReason.QUEUE,
        "estimated": False,
        "assumed": False,
        "forecast_finish": NOW,
        "target_date": TODAY,
        "status_since": NOW,
        "pending_status": PromiseStatus.GREEN,
        "pending_since": NOW,
        "walk_at": NOW,
        "computed_at": NOW,
    }
    repo = SqlAlchemyPromiseStatusRepository(g.db)
    await repo.save_lot_statuses(
        [LotPromiseStatus(id=0, lot_id=lot.id, deciding_position_id=None, **common)]
    )
    await repo.save_project_statuses(
        [
            ProjectPromiseStatus(
                id=0,
                project_id=project.id,
                deciding_lot_id=lot.id,
                lot_count=1,
                green_lot_count=0,
                **common,
            )
        ]
    )
    # A draft carries no promise, so the lot is planned for the id read.
    await g.db.execute(
        update(ProductionLotOrmModel)
        .where(ProductionLotOrmModel.id == lot.id)
        .values(status=LotStatus.PLANNED.value)
    )
    await g.db.commit()
    await r.get_open_lot_ids()
    await r.get_completed_lot_ids()
    # Back to the status its rows derive, for the drift check after the test.
    await g.db.execute(
        update(ProductionLotOrmModel)
        .where(ProductionLotOrmModel.id == lot.id)
        .values(status=LotStatus.DRAFT.value)
    )
    await g.db.commit()
    await r.get_all_lot_statuses()
    await r.get_lot_statuses_by_lot_ids([lot.id])
    await r.get_lot_ids_with_status(PromiseStatus.RED)
    await r.get_all_project_statuses()
    await r.get_project_statuses_by_project_ids([project.id])


@SCENARIOS.register(SqlAlchemyMachineCalendarRepository)
async def _calendar(g: Graph, r: Any) -> None:
    machine = await g.machine()
    exception = await SqlAlchemyMachineCalendarRepository(g.db).save_exception(
        make(
            MachineCalendarException, available_minutes=60, creator_id=g.uid, machine_id=machine.id
        )
    )
    await SqlAlchemyMachineCalendarRepository(g.db).save_working_hours(
        make(MachineWorkingHours, weekly_hours={0: 480}, creator_id=g.uid, machine_id=machine.id)
    )
    holiday = await SqlAlchemyMachineCalendarRepository(g.db).save_holiday(
        make(
            TenantHoliday,
            category=HolidayCategory.PUBLIC_HOLIDAY,
            start_date=TODAY,
            end_date=TODAY,
            creator_id=g.uid,
        )
    )
    await g.db.commit()
    await r.get_holidays()
    await r.get_holiday_by_id(holiday.id)
    await r.get_exception_by_id(exception.id)
    await r.get_exception_by_machine_and_date(machine.id, exception.exception_date)
    await r.get_exceptions_by_machine_id(machine.id)
    await r.get_exceptions_by_machine_ids([machine.id])
    await r.get_working_hours_by_machine_id(machine.id)
    await r.get_working_hours_by_machine_ids([machine.id])


@SCENARIOS.register(SqlAlchemyMachineDowntimeRepository)
async def _downtimes(g: Graph, r: Any) -> None:
    machine = await g.machine()
    repo = SqlAlchemyMachineDowntimeRepository(g.db)
    downtime = await repo.save(
        make(
            MachineDowntime,
            machine_id=machine.id,
            started_at=NOW - timedelta(hours=1),
            reason=MachineDowntimeReason.BREAKDOWN,
            reported_by_id=g.uid,
        )
    )
    await g.db.commit()
    start, end = NOW - timedelta(days=1), NOW + timedelta(days=1)
    await r.get_by_id(downtime.id)
    await r.get_for_update(downtime.id)
    await r.get_multi(MachineDowntimeFilterDto())
    await r.get_open_by_machine_ids([machine.id])
    await r.get_open_by_machine_ids([machine.id], started_by=NOW)
    await r.get_overlapping([machine.id], start, end)


@SCENARIOS.register(SqlAlchemyManufacturingAssessmentRepository)
async def _assessments(g: Graph, r: Any) -> None:
    order = await g.production_order()
    await SqlAlchemyManufacturingAssessmentRepository(g.db).save(
        make(
            ManufacturingAssessment,
            production_order_id=order.id,
            operator_id=g.other_user.id,
            actual_minutes_per_piece=3,
            complexity=ComplexityClass.NORMAL,
        )
    )
    await g.db.commit()
    await r.get_by_production_order_id(order.id)


@SCENARIOS.register(SqlAlchemyProductionOrderFileRepository)
async def _production_order_files(g: Graph, r: Any) -> None:
    order = await g.production_order()
    category = next(iter(ProductionOrderFileCategory))
    file = await SqlAlchemyProductionOrderFileRepository(g.db).save(
        make(
            ProductionOrderFile,
            production_order_id=order.id,
            category=category,
            uploaded_by_user_id=g.uid,
            **file_fields("production-order"),
        )
    )
    await g.db.commit()
    await r.get_by_id(file.id)
    await r.get_by_item_id(order.id)
    await r.get_by_item_id_and_category(order.id, category)
    await r.get_by_item_ids([order.id])


@SCENARIOS.parametrize
async def test_read_methods_map_without_lazy_loads(repo_cls: type, db: AsyncSession) -> None:
    await SCENARIOS.run(repo_cls, db)


_WEEK = {day: () for day in range(7)}


async def _shift(g: Graph) -> Shift:
    saved = await SqlAlchemyShiftRepository(g.db).save(
        make(Shift, name="Early", weekly_hours=_WEEK, changes=[], creator_id=g.uid)
    )
    await g.db.commit()
    return saved


@SCENARIOS.register(SqlAlchemyCrewRepository)
async def _crews(g: Graph, r: Any) -> None:
    fabrication = await g.fabrication_method()
    inspection = await g.inspection_method()
    crew = await SqlAlchemyCrewRepository(g.db).save(
        make(
            Crew,
            name="Milling",
            changes=[],
            members=[CrewMember(user_id=g.uid, is_lead=True)],
            fabrication_method_ids=[fabrication.id],
            inspection_method_ids=[inspection.id],
            creator_id=g.uid,
        )
    )
    await g.db.commit()
    await r.get_by_id(crew.id)
    await r.get_multi(CrewFilterDto())
    await r.get_all()
    await r.get_list_order()
    await r.next_sort_order()


@SCENARIOS.register(SqlAlchemyShiftRepository)
async def _shifts(g: Graph, r: Any) -> None:
    shift = await _shift(g)
    await r.get_by_id(shift.id)
    await r.get_by_ids([shift.id])
    await r.get_multi(ShiftFilterDto())
    await r.get_list_order()
    await r.next_sort_order()


async def _sample(g: Graph) -> LearnedEstimateSample:
    """A saved learning sample of the graph's production order."""
    order = await g.production_order()
    project = await g.project()
    item = await g.made_item()
    repo = SqlAlchemyLearnedEstimateSampleRepository(g.db)
    sample = await repo.add(
        LearnedEstimateSample(
            id=0,
            production_order_id=order.id,
            production_order_number=order.production_order_number,
            project_id=project.id,
            made_item_id=item.id,
            part_number=item.part_number,
            revision=item.revision,
            method_keys=("f1",),
            is_inspection=False,
            expected_complexity=ComplexityClass.NORMAL,
            assessed_complexity=None,
            source=SampleSource.INTERVALS,
            actual_setup_minutes=None,
            actual_attended_minutes=None,
            actual_unattended_minutes=None,
            actual_total_minutes=60.0,
            pieces=10.0,
            quantity=10.0,
            estimates=SampleEstimates(pdm_minutes_per_piece=2.0),
            completed_at=NOW,
            created=NOW,
        )
    )
    await g.db.commit()
    return sample


@SCENARIOS.register(SqlAlchemyLearnedEstimateSampleRepository)
async def _learned_estimate_samples(g: Graph, r: Any) -> None:
    sample = await _sample(g)
    await r.get_active()
    await r.get_active_by_project_ids([sample.project_id])
    await r.get_active_by_order_ids([sample.production_order_id])
    await r.get_completed_order_ids_without_sample(10)
    await r.get_sample_ids_of_reopened_orders()
    await r.get_order_ids_with_newer_assessment()
    await r.get_manual_order_ids_worked_between(NOW - timedelta(days=1), NOW)


async def _rate(g: Graph, kind: CostRateKind) -> CostRate:
    rate = await SqlAlchemyCostRateRepository(g.db).save(
        CostRate(
            id=0,
            created=NOW,
            changed=None,
            kind=kind,
            machine_id=None,
            valid_from=TODAY,
            amount=6000,
            note=None,
            creator_id=g.uid,
        )
    )
    await g.db.commit()
    return rate


async def _order_cost(g: Graph) -> ProductionOrderCost:
    """The active cost of the graph's production order, as manual work."""
    sample = await _sample(g)
    rate = await _rate(g, CostRateKind.PRODUCTION_LABOUR)
    terms = CostTerms(
        machine_rate_id=None,
        machine_hourly=0,
        labour_rate_id=rate.id,
        labour_hourly=rate.amount,
        tending_load=100.0,
        persons=1.0,
    )
    cost = await SqlAlchemyProductionOrderCostRepository(g.db).add(
        build_cost(sample, None, terms, 0.0, NOW)
    )
    await g.db.commit()
    return cost


@SCENARIOS.register(SqlAlchemyCostRateRepository)
async def _cost_rates(g: Graph, r: Any) -> None:
    rate_id = (await _order_cost(g)).terms.labour_rate_id
    await r.get_by_id(rate_id)
    await r.get_history(CostRateKind.PRODUCTION_LABOUR, None)
    await r.get_started_by(TODAY)
    assert await r.get_used_ids([rate_id]) == {rate_id}


@SCENARIOS.register(SqlAlchemyProductionOrderCostRepository)
async def _production_order_costs(g: Graph, r: Any) -> None:
    cost = await _order_cost(g)
    scope = CostScope(date_from=TODAY - timedelta(days=366), date_to=TODAY + timedelta(days=366))
    await r.get_active_by_order_ids([cost.production_order_id])
    sums = await r.get_project_sums(cost.project_id)
    assert (sums.labour, sums.completed_orders, sums.uncosted_orders) == (6000, 1, 0)
    await r.get_completed_between(scope, UTC)
    assert await r.count_uncosted_between(scope, UTC) == 0
    await r.maybe_empty.get_awaiting_replacement()

    await g.db.execute(update(ProductionOrderCostOrmModel).values(superseded_at=NOW))
    await g.db.commit()
    await r.get_awaiting_replacement()
    await r.get_uncosted()
    assert await r.count_uncosted_between(scope, UTC) == 1


@SCENARIOS.register(SqlAlchemyEngineeringTimeRepository)
async def _engineering_times(g: Graph, r: Any) -> None:
    item = await g.made_item()
    entry = await SqlAlchemyEngineeringTimeRepository(g.db).save(
        EngineeringTime(
            id=0,
            created=NOW,
            changed=None,
            made_item_id=item.id,
            person_id=g.uid,
            worked_on=TODAY,
            minutes=90,
            source=EngineeringTimeSource.MANUAL,
            note=None,
            creator_id=g.uid,
        )
    )
    await g.db.commit()
    await r.get_by_id(entry.id)
    await r.get_by_made_item_id(item.id)
    await r.get_uncosted()


@SCENARIOS.register(SqlAlchemyPersonPlanningRepository)
async def _person_planning(g: Graph, r: Any) -> None:
    shift = await _shift(g)
    machine = await g.machine()
    repo = SqlAlchemyPersonPlanningRepository(g.db)
    await repo.save_person(PersonPlanning(id=0, user_id=g.uid, default_shift_id=shift.id))
    absence = await repo.save_absence(
        PersonAbsence(
            id=0, user_id=g.uid, absence_date=TODAY, minutes=None, entered_by_id=g.uid, created=NOW
        )
    )
    exception = await repo.save_shift_exception(
        PersonShiftException(
            id=0,
            user_id=g.uid,
            exception_date=TODAY,
            shift_id=shift.id,
            extra_minutes=30,
            entered_by_id=g.uid,
            created=NOW,
        )
    )
    await repo.save_machine(MachinePlanning(id=0, machine_id=machine.id))
    await g.db.commit()
    await r.get_people_by_user_ids([g.uid])
    await r.get_absences([g.uid], TODAY, TODAY)
    await r.get_absence_by_id(absence.id)
    await r.get_absence_on(g.uid, TODAY)
    await r.get_shift_exceptions([g.uid], TODAY, TODAY)
    await r.get_shift_exception_by_id(exception.id)
    await r.get_shift_exception_on(g.uid, TODAY)
    await r.get_machines_by_machine_ids([machine.id])
