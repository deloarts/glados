"""Where an engineering time entry comes from."""

from enum import unique

from src.shared_kernel.domain.value_objects.value_enum import StrValueEnum


@unique
class EngineeringTimeSource(StrValueEnum):
    MANUAL = "manual"  # entered by a user
    ADD_IN = "add_in"  # reported by the SolidWorks add-in
