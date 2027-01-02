"""
Gathers what a made item would cost if a lot of it were made today
(domain/services/made_item_projection_rules.py): its work plan, how its
earlier lots were made, today's rates and the last purchase prices. It checks
no permission, so a use case that returns its result does.
"""

from collections import defaultdict
from collections.abc import Sequence
from datetime import datetime

from src.modules.catalogue.domain.entities.fabrication_method import FabricationMethod
from src.modules.catalogue.domain.entities.inspection_method import InspectionMethod
from src.modules.catalogue.domain.entities.made_item import MadeItem
from src.modules.catalogue.domain.entities.made_item_process import MadeItemProcess
from src.modules.catalogue.domain.value_objects.step_role import StepRole
from src.modules.catalogue.ports.outbound.catalogue_queries import IFabricationMethodQueries
from src.modules.catalogue.ports.outbound.catalogue_queries import IInspectionMethodQueries
from src.modules.fulfillment.domain.entities.lot_step import LotStep
from src.modules.fulfillment.domain.entities.machine_planning import MachinePlanning
from src.modules.fulfillment.domain.entities.order_item import OrderItem
from src.modules.fulfillment.domain.entities.production_order import ProductionOrder
from src.modules.fulfillment.domain.services.cost_rate_rules import rates_on
from src.modules.fulfillment.domain.services.lot_cost_rules import PLACED_LINE_STATUSES
from src.modules.fulfillment.domain.services.lot_cost_rules import LotPurchase
from src.modules.fulfillment.domain.services.lot_cost_rules import stock_purchase
from src.modules.fulfillment.domain.services.lot_material_rules import predicts_supplier_material
from src.modules.fulfillment.domain.services.made_item_projection_rules import LastMade
from src.modules.fulfillment.domain.services.made_item_projection_rules import MadeItemProjection
from src.modules.fulfillment.domain.services.made_item_projection_rules import ProjectedRun
from src.modules.fulfillment.domain.services.made_item_projection_rules import WorkKey
from src.modules.fulfillment.domain.services.made_item_projection_rules import choose_machine
from src.modules.fulfillment.domain.services.made_item_projection_rules import final_inspection_step
from src.modules.fulfillment.domain.services.made_item_projection_rules import group_processes
from src.modules.fulfillment.domain.services.made_item_projection_rules import last_made
from src.modules.fulfillment.domain.services.made_item_projection_rules import process_step
from src.modules.fulfillment.domain.services.made_item_projection_rules import project_run
from src.modules.fulfillment.domain.services.made_item_projection_rules import work_key
from src.modules.fulfillment.domain.value_objects.lot_cost import LotPurchaseKind
from src.modules.fulfillment.ports.outbound.fulfillment_settings_repository import (
    IFulfillmentSettingsRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.cost_rate_repository import (
    ICostRateRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.order_repository import (
    IOrderItemRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.person_planning_repository import (
    IPersonPlanningRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_lot_repository import (
    IProductionLotRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_machine_repository import (
    IProductionMachineRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_order_repository import (
    IProductionOrderRepository,
)
from src.modules.platform.application.services.tenant_timezone import tenant_zone
from src.shared_kernel.domain.services.clock import now_utc


class MadeItemProjections:
    def __init__(
        self,
        fabrication_methods: IFabricationMethodQueries,
        inspection_methods: IInspectionMethodQueries,
        lots: IProductionLotRepository,
        production_orders: IProductionOrderRepository,
        order_items: IOrderItemRepository,
        machines: IProductionMachineRepository,
        planning: IPersonPlanningRepository,
        rates: ICostRateRepository,
        settings: IFulfillmentSettingsRepository,
    ) -> None:
        self._fabrication_methods = fabrication_methods
        self._inspection_methods = inspection_methods
        self._lots = lots
        self._production_orders = production_orders
        self._order_items = order_items
        self._machines = machines
        self._planning = planning
        self._rates = rates
        self._settings = settings

    async def read(self, item: MadeItem, quantity: int) -> MadeItemProjection:
        """What `quantity` pieces of the item would cost today. The item
        comes with its work plan."""
        now = now_utc()
        groups = group_processes(item.processes)
        runs = await self._steps(groups, now)
        before, prices = await self._made_before(item.id)
        machines = await self._machines.get_all()
        defaults = await self._default_machines(runs)

        places: list[tuple[bool, LastMade | None]] = []
        for steps in runs:
            last = before.get(work_key(steps))
            places.append((last.external if last else predicts_supplier_material(steps), last))
        chosen = [
            None
            if external
            else choose_machine(
                steps,
                machines,
                last.machine_id if last else None,
                defaults.get(steps[0].inspection_method_id),
            )
            for steps, (external, last) in zip(runs, places, strict=True)
        ]
        planning = {
            p.machine_id: p
            for p in await self._planning.get_machines_by_machine_ids(
                sorted({m.id for m in chosen if m is not None})
            )
        }
        today = now.astimezone(await tenant_zone(self._settings)).date()
        rates = rates_on(await self._rates.get_started_by(today), today)

        projected: list[ProjectedRun] = []
        for steps, (external, _last), machine in zip(runs, places, chosen, strict=True):
            if external:
                purchase = stock_purchase(
                    "",
                    quantity,
                    "pcs",
                    1.0,
                    prices.get(work_key(steps)),
                    LotPurchaseKind.EXTERNAL_WORK,
                )
                projected.append(ProjectedRun(steps=tuple(steps), purchase=purchase))
                continue
            held = (
                planning.get(machine.id, MachinePlanning.default_for(machine.id))
                if machine
                else None
            )
            projected.append(project_run(steps, quantity, machine, held, rates))
        return MadeItemProjection(
            quantity=quantity,
            runs=tuple(projected),
            purchase=await self._material(item, groups, quantity, now),
        )

    async def _steps(
        self, groups: Sequence[Sequence[MadeItemProcess]], now: datetime
    ) -> list[list[LotStep]]:
        """The steps of each run, with the final inspection the settings add."""
        runs = [
            [process_step(process, await self._method(process)) for process in group]
            for group in groups
        ]
        settings = await self._settings.get_production()
        inspected = bool(groups) and groups[-1][-1].role == StepRole.INSPECTION
        if (
            groups
            and settings.require_qa
            and not inspected
            and settings.default_inspection_method_id is not None
        ):
            method = await self._inspection_methods.get_by_id(settings.default_inspection_method_id)
            if method is not None:
                runs.append([final_inspection_step(method, now)])
        return runs

    async def _method(
        self, process: MadeItemProcess
    ) -> FabricationMethod | InspectionMethod | None:
        if process.fabrication_method_id is not None:
            return await self._fabrication_methods.get_by_id(process.fabrication_method_id)
        if process.inspection_method_id is not None:
            return await self._inspection_methods.get_by_id(process.inspection_method_id)
        return None

    async def _default_machines(self, runs: Sequence[Sequence[LotStep]]) -> dict[int | None, int]:
        """The default machine of each inspection method that has one."""
        found: dict[int | None, int] = {}
        for method_id in {s.inspection_method_id for steps in runs for s in steps}:
            method = (
                await self._inspection_methods.get_by_id(method_id)
                if method_id is not None
                else None
            )
            if method is not None and method.default_machine_id is not None:
                found[method_id] = method.default_machine_id
        return found

    async def _made_before(
        self, made_item_id: int
    ) -> tuple[dict[WorkKey | None, LastMade], dict[WorkKey | None, OrderItem]]:
        """By work: how the item's newest lot with it did it, and the newest
        order line with a price that bought it."""
        positions = [
            position
            for lot in reversed(await self._lots.get_by_made_item_id(made_item_id))
            for position in lot.positions
        ]
        ids = [p.id for p in positions]
        orders: dict[int, list[ProductionOrder]] = defaultdict(list)
        for order in await self._production_orders.get_by_lot_position_ids(ids, facts_only=True):
            orders[order.lot_position_id].append(order)
        lines: dict[int | None, list[OrderItem]] = defaultdict(list)
        for line in await self._order_items.get_by_lot_position_ids(ids):
            if line.status in PLACED_LINE_STATUSES:
                lines[line.lot_position_id].append(line)
        made: dict[WorkKey | None, LastMade] = {}
        prices: dict[WorkKey | None, OrderItem] = {}
        for position in positions:
            key = work_key(position.steps)
            found = last_made(lines[position.id], orders[position.id])
            if found is not None:
                made.setdefault(key, found)
            priced = [line for line in lines[position.id] if line.price is not None]
            if priced:
                prices.setdefault(key, max(priced, key=lambda line: line.id))
        return made, prices

    async def _material(
        self,
        item: MadeItem,
        groups: Sequence[Sequence[MadeItemProcess]],
        quantity: int,
        now: datetime,
    ) -> LotPurchase | None:
        """One piece of the material source per made piece, as a lot demands
        it. None without a source, and when the supplier of the first run is
        expected to bring the material, whose price then holds it."""
        if item.source_item_id is None and item.bought_item_id is None:
            return None
        settings = await self._settings.get_production()
        if (
            settings.external_first_step_needs_no_material
            and groups
            and predicts_supplier_material(groups[0])
        ):
            return None
        last = await self._order_items.get_last_priced_line(
            source_item_id=item.source_item_id, bought_item_id=item.bought_item_id, by=now
        )
        return stock_purchase(item.source_label, quantity, "pcs", 1.0, last)
