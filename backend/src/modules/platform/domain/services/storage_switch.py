"""
The freeze on storage switches. The provider in the storage settings cannot
change, and the old migration that copies every file to another provider
refuses to run, until the background move per object replaces it: the old
migration lists the files once, so uploads made while it copies are lost.
A new installation picks its provider through the STORAGE__PROVIDER seed.
"""

from typing import NoReturn

from src.modules.platform.domain.exceptions import StorageSwitchFrozenError
from src.modules.platform.domain.value_objects.storage_provider import StorageProvider

_FROZEN = (
    "Switching the storage provider is not available in this version. A later version"
    " brings a safe switch that moves the files in the background."
)


def assert_provider_unchanged(current: StorageProvider, requested: StorageProvider) -> None:
    """Raise StorageSwitchFrozenError when `requested` differs from `current`."""
    if requested != current:
        raise StorageSwitchFrozenError(_FROZEN)


def refuse_storage_migration() -> NoReturn:
    """Raise StorageSwitchFrozenError: no migration between providers runs."""
    raise StorageSwitchFrozenError(_FROZEN)
