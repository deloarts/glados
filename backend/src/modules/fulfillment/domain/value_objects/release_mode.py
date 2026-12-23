"""How a lot is released to the floor (planning settings). Automatic
releases a lot once the material of its first step is in the house, manual
leaves it to a planner, and off counts every lot as released, which is how
the shop worked before release existed. Starting work is never blocked by
release in any mode."""

from enum import unique

from src.shared_kernel.domain.value_objects.value_enum import StrValueEnum


@unique
class ReleaseMode(StrValueEnum):
    MANUAL = "manual"
    AUTOMATIC = "automatic"
    OFF = "off"
