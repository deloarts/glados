"""The one answer of every storage adapter for a key that holds no file."""

from src.modules.platform.domain.exceptions import StoredFileNotFoundError
from src.modules.platform.infrastructure.logging.logger import log


def missing_file(key: str) -> StoredFileNotFoundError:
    """Logs the key, which the operator needs to find the lost file, and
    returns the error to raise. Its message leaves the key out because it
    also reaches people who are not signed in."""
    log.error("The stored file %r is missing in the storage.", key)
    return StoredFileNotFoundError("The file is missing in the storage.")
