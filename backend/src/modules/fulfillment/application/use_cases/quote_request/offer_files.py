"""
The documents of a supplier's offer on a quote request, on the shared
item-file core: list, upload, download and delete. Every category takes PDFs
only. Listing and downloading need a login, writing needs write:orders.

The request's change log keeps a delete, written under the request's row lock
so a colleague's write is not written over. The edit version stays, since the
offer itself did not change.
"""

from src.modules.fulfillment.application.dto.quote_request_file_dto import QuoteRequestFileResult
from src.modules.fulfillment.application.use_cases.quote_request._file_kind import QUOTE_FILE_KIND
from src.modules.fulfillment.domain.entities.quote_request_file import QuoteRequestFile
from src.modules.fulfillment.domain.errors import QuoteRequestNotFoundError
from src.modules.fulfillment.domain.value_objects.quote_file_category import QuoteFileCategory
from src.modules.fulfillment.ports.outbound.repositories.quote_request_file_repository import (
    IQuoteRequestFileRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.quote_request_file_repository import (
    IQuoteRequestSupplierRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.quote_request_repository import (
    IQuoteRequestRepository,
)
from src.modules.platform.application.services.file_attachments.base import DeleteItemFileBase
from src.modules.platform.application.services.file_attachments.base import DownloadItemFileBase
from src.modules.platform.application.services.file_attachments.base import GetItemFilesBase
from src.modules.platform.application.services.file_attachments.base import UploadItemFileBase
from src.modules.platform.application.services.lookup import found_or_raise
from src.modules.platform.application.services.storage_asset import (
    delete_storage_object_best_effort,
)
from src.modules.platform.domain.entities.user import User
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.storage_port import IStoragePort
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork
from src.shared_kernel.domain.services.changelog_service import append_changelog
from src.shared_kernel.domain.services.clock import now_utc


class GetOfferFiles(GetItemFilesBase[QuoteRequestFile, QuoteRequestFileResult]):
    _kind = QUOTE_FILE_KIND

    async def execute(self, item_id: int) -> list[QuoteRequestFileResult]:
        return await super().execute(item_id)


class UploadOfferFile(UploadItemFileBase[QuoteRequestFile, QuoteRequestFileResult]):
    _kind = QUOTE_FILE_KIND

    async def execute(
        self,
        actor: User,
        item_id: int,
        data: bytes,
        file_name: str,
        content_type: str,
        category: QuoteFileCategory,
    ) -> QuoteRequestFileResult:
        return await super().execute(actor, item_id, data, file_name, content_type, category)


class DownloadOfferFile(DownloadItemFileBase[QuoteRequestFile]):
    _kind = QUOTE_FILE_KIND

    async def execute(self, item_id: int, file_id: int) -> tuple[QuoteRequestFile, bytes, str]:
        return await super().execute(item_id, file_id)


class DeleteOfferFile(DeleteItemFileBase[QuoteRequestFile]):
    _kind = QUOTE_FILE_KIND

    def __init__(
        self,
        file_repo: IQuoteRequestFileRepository,
        storage: IStoragePort | None,
        *,
        row_repo: IQuoteRequestSupplierRepository,
        request_repo: IQuoteRequestRepository,
        uow: IUnitOfWork,
    ) -> None:
        super().__init__(file_repo, storage, uow=uow)
        self._rows = row_repo
        self._requests = request_repo

    async def execute(self, actor: User, file_id: int) -> None:
        QUOTE_FILE_KIND.assert_can_update(actor)
        file = await self._file(file_id)
        row = found_or_raise(
            await self._rows.get_by_id(file.supplier_row_id),
            QuoteRequestNotFoundError,
            f"Supplier entry #{file.supplier_row_id} not found.",
        )
        request = found_or_raise(
            await self._requests.get_by_id_for_update(row.quote_request_id),
            QuoteRequestNotFoundError,
            f"Quote request #{row.quote_request_id} not found.",
        )
        # Read again under the lock, so a file deleted meanwhile is recorded once.
        file = await self._file(file_id)

        await self._file_repo.delete(file)
        request.changed = now_utc()
        request.changes = append_changelog(
            request.changes,
            actor.full_name,
            f"Document {file.file_name!r} of {row.supplier_name} deleted.",
        )
        await self._requests.save(request)
        await self._uow.commit()

        # The blob goes only once the row deletion has committed, so a failed
        # commit leaves the row with its file intact. A failed blob delete
        # leaves an orphan, which is logged and not raised.
        if self._storage is not None:
            await delete_storage_object_best_effort(
                self._storage, file.storage_path, context=f"deleting offer document #{file_id}"
            )
        log.info("Offer document #%s (%r) deleted.", file_id, file.file_name)

    async def _file(self, file_id: int) -> QuoteRequestFile:
        file = await self._file_repo.get_by_id(file_id)
        if file is None:
            raise QUOTE_FILE_KIND.file_not_found_error(f"File #{file_id} not found.")
        return file
