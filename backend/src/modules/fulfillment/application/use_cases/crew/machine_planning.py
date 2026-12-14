"""
Reads and sets what planning knows about a machine beyond its calendar.
A machine without a stored row reads as the defaults. Setting needs
write:machines, the same as the rest of a machine.
"""

from src.modules.catalogue.domain.errors import ProductionMachineNotFoundError
from src.modules.fulfillment.application.dto.crew_dto import MachinePlanningResult
from src.modules.fulfillment.application.dto.crew_dto import SaveMachinePlanningCommand
from src.modules.fulfillment.application.mappers.crew_mapper import machine_planning_result
from src.modules.fulfillment.application.mappers.machine_calendar_mapper import (
    weekly_hours_from_dto,
)
from src.modules.fulfillment.domain.entities.machine_planning import MachinePlanning
from src.modules.fulfillment.domain.services.crew_rules import CrewRules
from src.modules.fulfillment.domain.services.scheduling.machine_calendar import (
    validate_weekly_hours,
)
from src.modules.fulfillment.ports.outbound.repositories.person_planning_repository import (
    IPersonPlanningRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_machine_repository import (
    IProductionMachineRepository,
)
from src.modules.platform.application.services.lookup import found_or_raise
from src.modules.platform.application.services.schedule_recompute_port import ScheduleRecompute
from src.modules.platform.application.services.schedule_recompute_port import (
    recompute_schedule_after_commit,
)
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.services.crud_permission_rules import assert_has_permission
from src.modules.platform.domain.value_objects.permission import Permission
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork
from src.shared_kernel.domain.services.clock import now_utc


class _MachinePlanningBase:
    def __init__(
        self, machines: IProductionMachineRepository, planning: IPersonPlanningRepository
    ) -> None:
        self._machines = machines
        self._planning = planning

    async def _current(self, machine_id: int) -> MachinePlanning:
        found_or_raise(
            await self._machines.get_by_id(machine_id),
            ProductionMachineNotFoundError,
            f"Production machine #{machine_id} not found.",
        )
        [current] = await self._planning.get_machines_by_machine_ids([machine_id]) or [
            MachinePlanning.default_for(machine_id)
        ]
        return current


class GetMachinePlanning(_MachinePlanningBase):
    async def execute(self, machine_id: int) -> MachinePlanningResult:
        return machine_planning_result(await self._current(machine_id))


class SetMachinePlanning(_MachinePlanningBase):
    def __init__(
        self,
        machines: IProductionMachineRepository,
        planning: IPersonPlanningRepository,
        *,
        uow: IUnitOfWork,
        recompute_schedule: ScheduleRecompute | None = None,
    ) -> None:
        """`recompute_schedule` runs after the commit, since the engine
        reads the machine's planning; the app wires one that runs only in
        the experimental mode."""
        super().__init__(machines, planning)
        self._uow = uow
        self._recompute = recompute_schedule

    async def execute(
        self, actor: User, machine_id: int, cmd: SaveMachinePlanningCommand
    ) -> MachinePlanningResult:
        assert_has_permission(actor, Permission.WRITE_MACHINES, "update", "machine planning")
        current = await self._current(machine_id)
        for value, name in (
            (cmd.tending_load, "tending load"),
            (cmd.default_unattended_share, "default unattended share"),
            (cmd.plannable_share, "plannable share"),
        ):
            CrewRules.assert_valid_share(value, name)
        weekly = weekly_hours_from_dto(cmd.unattended_weekly_hours)
        validate_weekly_hours(weekly)
        current.tending_load = cmd.tending_load
        current.default_unattended_share = cmd.default_unattended_share
        current.plannable_share = cmd.plannable_share
        current.unattended_weekly_hours = weekly
        current.changed = now_utc()
        current.changed_by_id = actor.id
        saved = await self._planning.save_machine(current)
        await self._uow.commit()
        await recompute_schedule_after_commit(
            self._recompute,
            after="changing a machine's planning; the change itself is committed.",
        )
        return machine_planning_result(saved)
