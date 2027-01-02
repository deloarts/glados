"""
Reads and keeps the hourly cost rates of the machines, of production labour
and of engineering labour. Reading needs read:costs and changing
write:costs. A rate may start in the past. Once the cost of finished work was
computed with a rate, its amount and start are fixed. What is in force today
is read in the tenant's timezone.
"""

from src.modules.catalogue.domain.errors import ProductionMachineNotFoundError
from src.modules.fulfillment.application.dto.cost_rate_dto import CostRateResult
from src.modules.fulfillment.application.dto.cost_rate_dto import CreateCostRateCommand
from src.modules.fulfillment.application.dto.cost_rate_dto import CurrentCostRatesResult
from src.modules.fulfillment.application.dto.cost_rate_dto import MachineHourlyCostResult
from src.modules.fulfillment.application.dto.cost_rate_dto import UpdateCostRateCommand
from src.modules.fulfillment.domain.entities.cost_rate import CostRate
from src.modules.fulfillment.domain.entities.machine_planning import DEFAULT_TENDING_LOAD
from src.modules.fulfillment.domain.errors import CostRateDayTakenError
from src.modules.fulfillment.domain.errors import CostRateInUseError
from src.modules.fulfillment.domain.errors import CostRateNotFoundError
from src.modules.fulfillment.domain.services.cost_rate_rules import CostRateRules
from src.modules.fulfillment.domain.services.cost_rate_rules import hourly_with_staff
from src.modules.fulfillment.domain.services.cost_rate_rules import rates_on
from src.modules.fulfillment.domain.value_objects.cost_rate_kind import CostRateKind
from src.modules.fulfillment.ports.outbound.fulfillment_settings_repository import (
    IFulfillmentSettingsRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.cost_rate_repository import (
    ICostRateRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.person_planning_repository import (
    IPersonPlanningRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_machine_repository import (
    IProductionMachineRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_order_cost_repository import (
    IProductionOrderCostRepository,
)
from src.modules.platform.application.services.lookup import found_or_raise
from src.modules.platform.application.services.tenant_timezone import tenant_zone
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.services.cost_permission_rules import assert_can_read_costs
from src.modules.platform.domain.services.cost_permission_rules import assert_can_write_costs
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork
from src.shared_kernel.domain.services.changelog_service import append_changelog
from src.shared_kernel.domain.services.clock import now_utc


def _result(rate: CostRate, used: set[int]) -> CostRateResult:
    return CostRateResult.model_validate({**vars(rate), "in_use": rate.id in used})


def _in_use(rate: CostRate) -> CostRateInUseError:
    return CostRateInUseError(f"Finished work was costed with cost rate #{rate.id}.")


class GetCostRates:
    """The history of one machine or kind of labour, newest start first."""

    def __init__(self, rates: ICostRateRepository, costs: IProductionOrderCostRepository) -> None:
        self._rates = rates
        self._costs = costs

    async def execute(
        self, actor: User, kind: CostRateKind, machine_id: int | None
    ) -> list[CostRateResult]:
        assert_can_read_costs(actor)
        CostRateRules.assert_machine_matches_kind(kind, machine_id)
        history = await self._rates.get_history(kind, machine_id)
        used = await self._costs.get_used_rate_ids([r.id for r in history])
        return [_result(r, used) for r in history]


class GetCurrentCostRates:
    """What an hour costs today. A machine without a rate is left out, and
    its cost with staff is empty while no production labour rate holds."""

    def __init__(
        self,
        rates: ICostRateRepository,
        planning: IPersonPlanningRepository,
        settings: IFulfillmentSettingsRepository,
    ) -> None:
        self._rates = rates
        self._planning = planning
        self._settings = settings

    async def execute(self, actor: User) -> CurrentCostRatesResult:
        assert_can_read_costs(actor)
        day = now_utc().astimezone(await tenant_zone(self._settings)).date()
        current = rates_on(await self._rates.get_started_by(day), day)
        labour = current.get((CostRateKind.PRODUCTION_LABOUR, None))
        engineering = current.get((CostRateKind.ENGINEERING_LABOUR, None))
        machines = {r.machine_id: r for r in current.values() if r.machine_id is not None}
        tending = {
            p.machine_id: p.tending_load
            for p in await self._planning.get_machines_by_machine_ids(sorted(machines))
        }
        return CurrentCostRatesResult(
            day=day,
            production_labour=labour.amount if labour else None,
            engineering_labour=engineering.amount if engineering else None,
            machines=[
                MachineHourlyCostResult(
                    machine_id=machine_id,
                    without_staff=rate.amount,
                    with_staff=hourly_with_staff(
                        rate.amount, labour.amount, tending.get(machine_id, DEFAULT_TENDING_LOAD)
                    )
                    if labour
                    else None,
                    valid_from=rate.valid_from,
                )
                for machine_id, rate in sorted(machines.items())
            ],
        )


class _CostRateWrite:
    def __init__(
        self,
        rates: ICostRateRepository,
        costs: IProductionOrderCostRepository,
        *,
        uow: IUnitOfWork,
    ) -> None:
        self._rates = rates
        self._costs = costs
        self._uow = uow

    async def _get(self, rate_id: int) -> CostRate:
        return found_or_raise(
            await self._rates.get_by_id(rate_id),
            CostRateNotFoundError,
            f"Cost rate #{rate_id} not found.",
        )

    async def _used(self, rate: CostRate) -> set[int]:
        return await self._costs.get_used_rate_ids([rate.id])

    async def _assert_day_free(self, rate: CostRate) -> None:
        for other in await self._rates.get_history(rate.kind, rate.machine_id):
            if other.id != rate.id and other.valid_from == rate.valid_from:
                raise CostRateDayTakenError(
                    f"Cost rate #{other.id} already starts on {rate.valid_from.isoformat()}."
                )


class CreateCostRate(_CostRateWrite):
    def __init__(
        self,
        rates: ICostRateRepository,
        costs: IProductionOrderCostRepository,
        machines: IProductionMachineRepository,
        *,
        uow: IUnitOfWork,
    ) -> None:
        super().__init__(rates, costs, uow=uow)
        self._machines = machines

    async def execute(self, actor: User, cmd: CreateCostRateCommand) -> CostRateResult:
        assert_can_write_costs(actor)
        CostRateRules.assert_machine_matches_kind(cmd.kind, cmd.machine_id)
        if cmd.machine_id is not None:
            found_or_raise(
                await self._machines.get_by_id(cmd.machine_id),
                ProductionMachineNotFoundError,
                f"Production machine #{cmd.machine_id} not found.",
            )
        now = now_utc()
        rate = CostRate(
            id=0,
            created=now,
            changed=now,
            changes=append_changelog([], actor.full_name, "Cost rate created."),
            kind=cmd.kind,
            machine_id=cmd.machine_id,
            valid_from=cmd.valid_from,
            amount=cmd.amount,
            note=cmd.note,
            creator_id=actor.id,
        )
        await self._assert_day_free(rate)
        saved = await self._rates.save(rate)
        await self._uow.commit()
        log.info(f"Created {saved.kind.value} cost rate #{saved.id}.")
        return _result(saved, set())


class UpdateCostRate(_CostRateWrite):
    async def execute(
        self, actor: User, rate_id: int, cmd: UpdateCostRateCommand
    ) -> CostRateResult:
        assert_can_write_costs(actor)
        rate = await self._get(rate_id)
        used = await self._used(rate)
        # The note explains the rate and may change at any time.
        if used and (cmd.valid_from, cmd.amount) != (rate.valid_from, rate.amount):
            raise _in_use(rate)
        before = f"{rate.amount} from {rate.valid_from.isoformat()}"
        rate.valid_from = cmd.valid_from
        rate.amount = cmd.amount
        rate.note = cmd.note
        await self._assert_day_free(rate)
        rate.changed = now_utc()
        rate.changes = append_changelog(
            rate.changes,
            actor.full_name,
            f"Cost rate corrected, was {before}, is {rate.amount} "
            f"from {rate.valid_from.isoformat()} (cents per hour).",
        )
        saved = await self._rates.save(rate)
        await self._uow.commit()
        log.info(f"Updated cost rate #{rate_id}.")
        return _result(saved, used)


class DeleteCostRate(_CostRateWrite):
    async def execute(self, actor: User, rate_id: int) -> None:
        assert_can_write_costs(actor)
        rate = await self._get(rate_id)
        if await self._used(rate):
            raise _in_use(rate)
        await self._rates.delete(rate)
        await self._uow.commit()
        log.info(f"Deleted cost rate #{rate_id}.")
