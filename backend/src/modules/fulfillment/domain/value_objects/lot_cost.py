"""What a purchased part of a lot's cost is for, and how far its amount is
known."""

from enum import unique

from src.shared_kernel.domain.value_objects.value_enum import StrValueEnum


@unique
class LotPurchaseKind(StrValueEnum):
    MATERIAL = "material"
    EXTERNAL_WORK = "external_work"

    @classmethod
    def default(cls) -> "LotPurchaseKind":
        return cls.MATERIAL


@unique
class LotPurchaseBasis(StrValueEnum):
    """Where the amount comes from, or why there is none."""

    ORDER = "order"  # the price of the order line that bought it
    LAST_PRICE = "last_price"  # from stock, at the last price paid before
    NO_PRICE = "no_price"  # the order line carries no price
    NO_PURCHASE = "no_purchase"  # from stock, and never bought at a price before
    MADE_ITEM = "made_item"  # rework: the input is a made item of our own

    @classmethod
    def default(cls) -> "LotPurchaseBasis":
        return cls.ORDER
