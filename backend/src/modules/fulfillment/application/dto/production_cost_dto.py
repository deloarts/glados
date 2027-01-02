"""DTOs of what production cost. Amounts are net cents."""

from datetime import date
from datetime import datetime

from src.modules.fulfillment.domain.value_objects.cost_gap import CostGap
from src.modules.fulfillment.domain.value_objects.lot_cost import LotPurchaseBasis
from src.modules.fulfillment.domain.value_objects.lot_cost import LotPurchaseKind
from src.modules.fulfillment.domain.value_objects.lot_status import LotStatus
from src.modules.platform.application.dto.base import ResultModel


class LotPurchaseResult(ResultModel):
    kind: LotPurchaseKind
    basis: LotPurchaseBasis
    name: str
    quantity: float
    unit: str
    amount: int | None
    order_id: int | None
    order_item_id: int | None


class LotCostResult(ResultModel):
    lot_id: int
    lot_number: str
    purchases: list[LotPurchaseResult]
    material: int
    external_work: int
    machine: int
    labour: int
    total: int
    missing: int
    uncosted_orders: int
    estimated: bool
    good_pieces: float
    per_piece: int | None


class OpenOrdersCostResult(ResultModel):
    """What the lot's orders that are not completed yet are expected to cost
    at today's rates."""

    orders: int
    machine: int
    labour: int
    total: int
    unknown_orders: int  # open orders nobody can tell the cost of yet


class LotCostWithOpenOrdersResult(LotCostResult):
    open: OpenOrdersCostResult


class MadeItemLotCostResult(LotCostResult):
    status: LotStatus
    project_id: int
    project_number: str
    quantity: float
    completed_at: datetime | None


class FinishedLotsCostResult(ResultModel):
    lots: int
    good_pieces: float
    material: int
    external_work: int
    machine: int
    labour: int
    total: int
    per_piece: int | None
    missing: int
    uncosted_orders: int
    estimated: bool


class EngineeringCostResult(ResultModel):
    minutes: int
    amount: int
    uncosted_minutes: int
    per_piece: int | None


class MadeItemCostResult(ResultModel):
    made_item_id: int
    # Over the completed and scrapped lots.
    finished: FinishedLotsCostResult
    engineering: EngineeringCostResult
    # Newest first. A canceled lot is listed only when it cost something.
    lots: list[MadeItemLotCostResult]


class OrderCostPartResult(ResultModel):
    minutes: float
    machine: int
    labour: int


class OrderCostResult(ResultModel):
    # False for the expected cost of an open order.
    is_actual: bool
    # True when the split into attended and unattended work is a plan.
    split_estimated: bool
    setup: OrderCostPartResult
    attended: OrderCostPartResult
    unattended: OrderCostPartResult
    machine: int
    labour: int
    total: int
    # Cents per hour. None for work without a machine.
    machine_hourly: int | None
    machine_rate_from: date | None
    labour_hourly: int
    labour_rate_from: date | None
    persons: float
    tending_load: float


class ProductionOrderCostResult(ResultModel):
    production_order_id: int
    # None while it is unknown, and for a canceled order.
    cost: OrderCostResult | None
    # What is missing to know it. Empty without a cost means that the next
    # run of the cost job writes it.
    gaps: list[CostGap]


class ProjectCostResult(ResultModel):
    """The in-house work of a project's completed orders."""

    project_id: int
    machine: int
    labour: int
    total: int
    completed_orders: int
    uncosted_orders: int


class MachineMonthCostResult(ResultModel):
    month: date  # its first day
    machine: int
    labour: int
    total: int


class MachineCostResult(ResultModel):
    machine_id: int | None  # None for work without a machine
    machine_name: str | None
    months: list[MachineMonthCostResult]
    machine: int
    labour: int
    total: int


class MachineCostsResult(ResultModel):
    # Every month of the period, oldest first. A machine lists only the
    # months it was worked on.
    months: list[date]
    rows: list[MachineCostResult]
    uncosted_orders: int
