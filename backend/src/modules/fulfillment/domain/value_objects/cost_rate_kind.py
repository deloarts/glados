"""
What an hourly cost rate values: an hour of one machine without staff, an
hour of one person in production, or an hour of one person in engineering.
"""

from enum import unique

from src.shared_kernel.domain.value_objects.value_enum import StrValueEnum


@unique
class CostRateKind(StrValueEnum):
    MACHINE = "machine"
    PRODUCTION_LABOUR = "production_labour"
    ENGINEERING_LABOUR = "engineering_labour"
