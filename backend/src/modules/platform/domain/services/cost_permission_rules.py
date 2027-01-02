"""
Who may see and change money. Every price, offer, extra cost, rate and sum of
them follows these two permissions, in every module. Changing one needs the
right to see it as well, because nobody can keep a value they are not shown.
"""

from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.services.crud_permission_rules import assert_has_permission
from src.modules.platform.domain.value_objects.permission import Permission


def can_read_costs(actor: User) -> bool:
    return actor.has_permission(Permission.READ_COSTS)


def can_write_costs(actor: User) -> bool:
    return can_read_costs(actor) and actor.has_permission(Permission.WRITE_COSTS)


def assert_can_read_costs(actor: User) -> None:
    assert_has_permission(actor, Permission.READ_COSTS, "read", "costs")


def assert_can_write_costs(actor: User) -> None:
    assert_can_read_costs(actor)
    assert_has_permission(actor, Permission.WRITE_COSTS, "change", "costs")
