"""
Works out what a made item would cost if a lot of it were made today: the
planned time of its work plan at today's rates, and its purchases at the last
price paid. Nothing of it is stored. No I/O.

A run is what becomes one position of a lot. It is done where it was last
done. One that was never made goes to a supplier when its methods are usually
outsourced, and otherwise to the first machine of the hand-kept list that can
do it. What nobody knows the cost of is counted, never taken as zero.
"""

import itertools
from collections.abc import Iterable
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from src.modules.catalogue.domain.entities.fabrication_method import FabricationMethod
from src.modules.catalogue.domain.entities.inspection_method import InspectionMethod
from src.modules.catalogue.domain.entities.made_item_process import MadeItemProcess
from src.modules.catalogue.domain.errors import MachineCapabilityMismatchError
from src.modules.catalogue.domain.value_objects.step_role import StepRole
from src.modules.fulfillment.domain.entities.cost_rate import CostRate
from src.modules.fulfillment.domain.entities.lot_step import LotStep
from src.modules.fulfillment.domain.entities.machine_planning import MachinePlanning
from src.modules.fulfillment.domain.entities.order_item import OrderItem
from src.modules.fulfillment.domain.entities.production_machine import ProductionMachine
from src.modules.fulfillment.domain.entities.production_order import ProductionOrder
from src.modules.fulfillment.domain.entities.production_order_cost import CostParts
from src.modules.fulfillment.domain.entities.production_order_cost import WorkMinutes
from src.modules.fulfillment.domain.services.cost_rate_rules import RateKey
from src.modules.fulfillment.domain.services.lot_cost_rules import LotPurchase
from src.modules.fulfillment.domain.services.production_order_cost_rules import build_terms
from src.modules.fulfillment.domain.services.production_order_cost_rules import cost_parts
from src.modules.fulfillment.domain.services.production_order_cost_rules import planned_minutes
from src.modules.fulfillment.domain.services.production_order_cost_rules import (
    planned_unattended_share,
)
from src.modules.fulfillment.domain.services.production_order_rules import assert_capability_match
from src.modules.fulfillment.domain.services.production_order_rules import (
    compute_estimated_duration_minutes,
)
from src.modules.fulfillment.domain.services.production_order_rules import position_is_manual
from src.modules.fulfillment.domain.services.production_order_rules import (
    position_requires_qa_machine,
)
from src.modules.fulfillment.domain.value_objects.cost_gap import CostGap
from src.modules.fulfillment.domain.value_objects.cost_rate_kind import CostRateKind
from src.modules.fulfillment.domain.value_objects.production_status import ProductionOrderStatus

# The role of a run with the methods of its steps, which tells the same work
# apart in the work plan and in the lots made before.
WorkKey = tuple[StepRole, tuple[int, ...]]


@dataclass(frozen=True, kw_only=True)
class LastMade:
    """How the same work was done last. An order that waits in a pool or has
    no machine leaves `machine_id` empty."""

    external: bool
    machine_id: int | None = None


@dataclass(frozen=True, kw_only=True)
class ProjectedRun:
    """One run of the work plan. External work has a `purchase`, and work in
    house has its time and cost, or the `gaps` that leave the cost unknown."""

    steps: tuple[LotStep, ...]
    machine: ProductionMachine | None = None
    purchase: LotPurchase | None = None
    minutes: WorkMinutes | None = None
    parts: CostParts | None = None
    gaps: tuple[CostGap, ...] = ()

    @property
    def is_known(self) -> bool:
        return self.parts is not None or (
            self.purchase is not None and self.purchase.amount is not None
        )


@dataclass(frozen=True, kw_only=True)
class MadeItemProjection:
    """Net cents. The sums hold what is known, and `missing` counts the runs
    and purchases that are not."""

    quantity: int
    runs: tuple[ProjectedRun, ...]
    purchase: LotPurchase | None  # the raw material, None when no lot would buy any

    @property
    def material(self) -> int:
        return (self.purchase.amount or 0) if self.purchase else 0

    @property
    def external_work(self) -> int:
        return sum(run.purchase.amount or 0 for run in self.runs if run.purchase)

    @property
    def machine(self) -> int:
        return sum(run.parts.machine for run in self.runs if run.parts)

    @property
    def labour(self) -> int:
        return sum(run.parts.labour for run in self.runs if run.parts)

    @property
    def total(self) -> int:
        return self.material + self.external_work + self.machine + self.labour

    @property
    def per_piece(self) -> int:
        return round(self.total / self.quantity)

    @property
    def missing(self) -> int:
        unpriced = self.purchase is not None and self.purchase.amount is None
        return sum(1 for run in self.runs if not run.is_known) + int(unpriced)


def group_processes(processes: Iterable[MadeItemProcess]) -> list[list[MadeItemProcess]]:
    """The processes by run: consecutive ones of the same group, as the
    creation of a lot turns them into positions."""
    ordered = sorted(processes, key=lambda p: p.position)
    return [list(group) for _, group in itertools.groupby(ordered, key=lambda p: p.group_index)]


def process_step(
    process: MadeItemProcess, method: FabricationMethod | InspectionMethod | None
) -> LotStep:
    """The step a lot made today would have for the process."""
    return LotStep(
        id=0,
        created=process.created,
        note=process.note,
        estimated_setup_minutes=process.estimated_setup_minutes,
        estimated_minutes_per_piece=process.estimated_minutes_per_piece,
        sequence=process.position,
        creator_id=process.creator_id,
        fabrication_method_id=process.fabrication_method_id,
        lot_id=0,
        position_id=0,
        source_process_id=process.id,
        role=process.role,
        inspection_method_id=process.inspection_method_id,
        fabrication_method_name=process.fabrication_method_name,
        fabrication_method_requires_machine=(
            process.role == StepRole.FABRICATION
            and (not isinstance(method, FabricationMethod) or method.requires_machine)
        ),
        fabrication_method_required_external=process.fabrication_method_required_external,
        inspection_method_name=process.inspection_method_name,
        method_persons_required=method.persons_required if method else 1,
    )


def final_inspection_step(method: InspectionMethod, now: datetime) -> LotStep:
    """The step of the inspection a lot gets at its end when the settings ask
    for one and the work plan has none."""
    return LotStep(
        id=0,
        created=now,
        note=None,
        estimated_setup_minutes=method.default_setup_minutes,
        estimated_minutes_per_piece=method.default_minutes_per_piece,
        sequence=0,
        creator_id=method.creator_id,
        fabrication_method_id=None,
        lot_id=0,
        position_id=0,
        source_process_id=None,
        role=StepRole.INSPECTION,
        inspection_method_id=method.id,
        fabrication_method_requires_machine=False,
        inspection_method_name=method.name,
        method_persons_required=method.persons_required,
    )


def work_key(steps: Sequence[LotStep]) -> WorkKey | None:
    """None without a step."""
    if not steps:
        return None
    ids = (s.fabrication_method_id or s.inspection_method_id or 0 for s in steps)
    return steps[0].role, tuple(sorted(ids))


def last_made(lines: Sequence[OrderItem], orders: Sequence[ProductionOrder]) -> LastMade | None:
    """How one position of an earlier lot was done, from its placed order
    lines and its production orders, or None when nothing of it was. Work
    done partly in house counts as in house."""
    live = [o for o in orders if o.status != ProductionOrderStatus.CANCELED]
    if live:
        on_machine = [o for o in live if o.machine_id is not None]
        newest = max(on_machine or live, key=lambda o: o.id)
        return LastMade(external=False, machine_id=newest.machine_id)
    return LastMade(external=True) if lines else None


def choose_machine(
    steps: Sequence[LotStep],
    machines: Sequence[ProductionMachine],
    last_id: int | None,
    default_id: int | None,
) -> ProductionMachine | None:
    """The machine for the run among `machines`, which come in the hand-kept
    order without archived ones: the one it was last made on, else, for an
    inspection, its method's default, else the first capable one. An
    inspection needs no machine, and manual work has none."""
    held = list(steps)
    if position_is_manual(held) and not position_requires_qa_machine(held):
        return None
    capable = [m for m in machines if _can_do(m, held)]
    by_id = {m.id: m for m in capable}
    for machine_id in (last_id, default_id):
        if machine_id in by_id:
            return by_id[machine_id]
    if position_requires_qa_machine(held):
        return None
    return capable[0] if capable else None


def _can_do(machine: ProductionMachine, steps: list[LotStep]) -> bool:
    try:
        assert_capability_match(machine, steps)
    except MachineCapabilityMismatchError:
        return False
    return True


def project_run(
    steps: Sequence[LotStep],
    quantity: int,
    machine: ProductionMachine | None,
    planning: MachinePlanning | None,
    rates: dict[RateKey, CostRate],
) -> ProjectedRun:
    """The cost of a run done in house. `planning` belongs to `machine`."""
    held = list(steps)
    machine_rate = rates.get((CostRateKind.MACHINE, machine.id)) if machine else None
    labour_rate = rates.get((CostRateKind.PRODUCTION_LABOUR, None))
    duration = compute_estimated_duration_minutes(held, quantity)
    gaps: list[CostGap] = []
    if machine is None and any(s.fabrication_method_requires_machine for s in held):
        gaps.append(CostGap.MACHINE)
    if machine is not None and machine_rate is None:
        gaps.append(CostGap.MACHINE_RATE)
    if labour_rate is None:
        gaps.append(CostGap.LABOUR_RATE)
    # One step without a time would make the whole run look cheaper.
    if duration <= 0 or any(s.estimated_minutes_per_piece is None for s in held):
        gaps.append(CostGap.TIME)
    if gaps or labour_rate is None:
        return ProjectedRun(steps=tuple(held), machine=machine, gaps=tuple(gaps))
    minutes = planned_minutes(
        duration,
        sum(s.estimated_setup_minutes or 0 for s in held),
        planned_unattended_share(held, planning.default_unattended_share) if planning else 0.0,
    )
    return ProjectedRun(
        steps=tuple(held),
        machine=machine,
        minutes=minutes,
        parts=cost_parts(minutes, build_terms(machine_rate, labour_rate, planning, held)),
    )
