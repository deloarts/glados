"""Why a production order has no cost, neither a real nor an expected one."""

from enum import unique

from src.shared_kernel.domain.value_objects.value_enum import StrValueEnum


@unique
class CostGap(StrValueEnum):
    MACHINE = "machine"  # waits in a pool, so its machine is not known yet
    MACHINE_RATE = "machine_rate"  # no rate of the machine holds on the day
    LABOUR_RATE = "labour_rate"  # no labour rate holds on the day
    TIME = "time"  # no time was booked or planned

    @classmethod
    def default(cls) -> "CostGap":
        return cls.TIME
