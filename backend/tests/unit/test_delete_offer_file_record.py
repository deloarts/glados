"""
Deleting a document of a supplier's offer leaves a line in the change log of
the quote request and does not count as an edit of it. No database, no HTTP.
"""

from datetime import UTC
from datetime import datetime

import pytest

from src.modules.fulfillment.application.use_cases.quote_request.offer_files import DeleteOfferFile
from src.modules.fulfillment.domain.entities.quote_request import QuoteRequest
from src.modules.fulfillment.domain.entities.quote_request import QuoteRequestSupplier
from src.modules.fulfillment.domain.entities.quote_request_file import QuoteRequestFile
from src.modules.fulfillment.domain.value_objects.quote_file_category import QuoteFileCategory
from src.modules.fulfillment.domain.value_objects.quote_request_status import QuoteRequestStatus
from src.modules.platform.domain.exceptions import DomainError
from src.modules.platform.domain.value_objects.permission import Permission
from tests.factories import make_user
from tests.unit.order._helpers import FakeUnitOfWork

NOW = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)


class _Store:
    """The document, its supplier entry and its request."""

    def __init__(self, *, deleted_while_waiting: bool = False) -> None:
        self.files = {
            7: QuoteRequestFile(
                id=7,
                supplier_row_id=11,
                file_name="offer.pdf",
                stored_name="stored",
                mime_type="application/pdf",
                size_bytes=10,
                storage_path="quotes/11/stored",
                sha256="0" * 64,
                category=QuoteFileCategory.OFFER,
                created=NOW,
                uploaded_by_user_id=1,
            )
        }
        self.request = QuoteRequest(
            id=3,
            request_number="RFQ-3",
            created=NOW,
            changed=None,
            changes=[],
            status=QuoteRequestStatus.SENT,
            creator_id=1,
            edit_version=4,
        )
        self.saved: list[QuoteRequest] = []
        self._deleted_while_waiting = deleted_while_waiting

    async def get_by_id(self, id: int) -> QuoteRequestFile | None:
        return self.files.get(id)

    async def delete(self, file: QuoteRequestFile) -> None:
        self.files.pop(file.id)


class _Rows:
    async def get_by_id(self, id: int) -> QuoteRequestSupplier:
        return QuoteRequestSupplier(
            id=id, quote_request_id=3, supplier_id=21, position=1, supplier_name="Acme"
        )


class _Requests:
    def __init__(self, store: _Store) -> None:
        self._store = store

    async def get_by_id_for_update(self, id: int) -> QuoteRequest | None:
        if self._store._deleted_while_waiting:
            self._store.files.clear()
        return self._store.request if id == 3 else None

    async def save(self, request: QuoteRequest) -> QuoteRequest:
        self._store.saved.append(request)
        return request


async def _delete(store: _Store) -> None:
    await DeleteOfferFile(
        store,  # type: ignore[arg-type]
        None,
        row_repo=_Rows(),  # type: ignore[arg-type]
        request_repo=_Requests(store),  # type: ignore[arg-type]
        uow=FakeUnitOfWork(),
    ).execute(make_user(permissions=[Permission.WRITE_ORDERS, Permission.READ_COSTS]), 7)


async def test_deleting_an_offer_document_is_in_the_request_change_log() -> None:
    store = _Store()

    await _delete(store)

    [saved] = store.saved
    assert "Document 'offer.pdf' of Acme deleted." in saved.changes[-1]
    assert store.files == {}


async def test_deleting_an_offer_document_leaves_the_edit_version() -> None:
    store = _Store()

    await _delete(store)

    assert store.saved[0].edit_version == 4


async def test_a_document_deleted_meanwhile_is_not_recorded_twice() -> None:
    store = _Store(deleted_while_waiting=True)

    with pytest.raises(DomainError):
        await _delete(store)

    assert store.saved == []
