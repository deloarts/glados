"""
Byte-serving counterpart to GetOrderFiles. Gated the same way as the list
route (a login, and read:costs for a document that quotes prices): the download gate must
equal the family's list gate, never the write gate, since the list route
already discloses this file's metadata (and, today, a fetchable URL) to
anyone who can call it.
"""

from src.modules.fulfillment.application.use_cases.order._file_kind import ORDER_FILE_KIND
from src.modules.fulfillment.domain.entities.order_file import OrderFile
from src.modules.fulfillment.domain.services.order_rules import OrderRules
from src.modules.platform.application.services.file_attachments.base import DownloadItemFileBase
from src.modules.platform.domain.entities.user import User


class DownloadOrderFile(DownloadItemFileBase[OrderFile]):
    _kind = ORDER_FILE_KIND

    async def execute(  # type: ignore[override]
        self, order_id: int, file_id: int, *, reader: User
    ) -> tuple[OrderFile, bytes, str]:
        found = await super().execute(order_id, file_id)
        OrderRules.assert_can_use_file_category(reader, found[0].category)
        return found
