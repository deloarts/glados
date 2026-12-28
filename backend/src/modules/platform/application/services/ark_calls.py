"""
Calls to Ark on behalf of an admin: ends the read transaction first, so no
pooled connection idles while Ark answers, and turns Ark's refusals into the
domain errors the API answers with.
"""

from collections.abc import Awaitable
from collections.abc import Callable

from src.modules.platform.domain.entities.ark import ArkError
from src.modules.platform.domain.exceptions import BackupNotFoundError
from src.modules.platform.domain.exceptions import BackupPausedError
from src.modules.platform.domain.exceptions import BackupRunInProgressError
from src.modules.platform.domain.exceptions import BackupsDisabledError
from src.modules.platform.domain.exceptions import BackupServiceUnavailableError
from src.modules.platform.domain.exceptions import DomainError
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.ark_client_port import IArkClient
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork


def _translate(exc: ArkError) -> DomainError:
    """The refusals an admin can act on keep their meaning; everything else
    becomes a fixed 503, with Ark's own words in the log."""
    if exc.code == "run_in_progress":
        return BackupRunInProgressError("Another backup run is in progress; try again later.")
    if exc.code == "paused":
        return BackupPausedError("The backups are paused.")
    if exc.code == "not_found":
        return BackupNotFoundError("Not found in the backup service.")
    log.warning("Ark refused a request: %s (%s)", exc.code, exc.message)
    return BackupServiceUnavailableError("The backup service does not answer.")


async def ask_ark[T](
    ark: IArkClient | None, uow: IUnitOfWork, call: Callable[[IArkClient], Awaitable[T]]
) -> T:
    """The answer of `call`. `ark` is None while ARK_URL is empty."""
    if ark is None:
        raise BackupsDisabledError("Backups are not set up on this server.")
    await uow.commit()
    try:
        return await call(ark)
    except ArkError as exc:
        raise _translate(exc) from exc
