"""Deletes an inspection evidence file attached to a production order.

A completion under a method that requires evidence is refused without a
measurement report, so the last report of an order with such results is kept
as well, until its results are reversed. The delete of a report is recorded on
the lot's timeline with what the file's row said about it.
"""

from src.modules.catalogue.domain.value_objects.step_role import StepRole
from src.modules.fulfillment.domain.entities.lot_position import LotPosition
from src.modules.fulfillment.domain.entities.production_order import ProductionOrder
from src.modules.fulfillment.domain.entities.production_order_file import ProductionOrderFile
from src.modules.fulfillment.domain.errors import LastMeasurementReportError
from src.modules.fulfillment.domain.errors import LotPositionNotFoundError
from src.modules.fulfillment.domain.errors import ProductionOrderFileNotFoundError
from src.modules.fulfillment.domain.errors import ProductionOrderNotFoundError
from src.modules.fulfillment.domain.services.lot_event_service import build_lot_event
from src.modules.fulfillment.domain.value_objects.lot_event_type import LotEventType
from src.modules.fulfillment.domain.value_objects.production_order_file_category import (
    ProductionOrderFileCategory,
)
from src.modules.fulfillment.ports.outbound.repositories.production_lot_repository import (
    IProductionLotRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_order_file_repository import (
    IProductionOrderFileRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_order_repository import (
    IProductionOrderRepository,
)
from src.modules.platform.application.services.lookup import found_or_raise
from src.modules.platform.application.services.storage_asset import (
    delete_storage_object_best_effort,
)
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.exceptions import InsufficientPermissionsError
from src.modules.platform.domain.services.quantities import quantity_gt
from src.modules.platform.domain.value_objects.permission import Permission
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.storage_port import IStoragePort
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork


class DeleteProductionOrderFile:
    def __init__(
        self,
        file_repo: IProductionOrderFileRepository,
        storage: IStoragePort | None,
        *,
        order_repo: IProductionOrderRepository,
        lot_repo: IProductionLotRepository,
        uow: IUnitOfWork,
    ) -> None:
        """The order repository locks the file's production order, so a
        completion that checks for evidence under that lock sees the file
        either still there or already gone, never a delete in flight."""
        self._file_repo = file_repo
        self._orders = order_repo
        self._lots = lot_repo
        self._storage = storage
        self._uow = uow

    async def execute(self, actor: User, file_id: int) -> None:
        if not actor.has_permission(Permission.WRITE_INSPECTIONS):
            raise InsufficientPermissionsError(
                f"User #{actor.id} ({actor.full_name}) cannot delete inspection evidence files."
            )

        file = found_or_raise(
            await self._file_repo.get_by_id(file_id),
            ProductionOrderFileNotFoundError,
            f"File #{file_id} not found.",
        )
        await self._orders.lock_for_update([file.production_order_id])
        # Read again under the lock: of two deletes of an order's last two
        # reports the second must see that the first one is gone.
        file = found_or_raise(
            await self._file_repo.get_by_id(file_id),
            ProductionOrderFileNotFoundError,
            f"File #{file_id} not found.",
        )
        await self._delete_report(actor, file)
        await self._uow.commit()

        # The blob goes only once the row deletion has committed, so a failed
        # commit leaves the row with its file intact. A failed blob delete
        # leaves an orphan, which is logged and not raised.
        if self._storage is not None:
            await delete_storage_object_best_effort(
                self._storage,
                file.storage_path,
                context=f"deleting production order file #{file_id}",
            )
        log.info("Production order file #%s (%r) deleted.", file_id, file.file_name)

    async def _delete_report(self, actor: User, file: ProductionOrderFile) -> None:
        """Every evidence file is a measurement report, the only category."""
        order = found_or_raise(
            await self._orders.get_by_id(file.production_order_id),
            ProductionOrderNotFoundError,
            f"Production order #{file.production_order_id} not found.",
        )
        position = found_or_raise(
            await self._lots.get_position_by_id(order.lot_position_id),
            LotPositionNotFoundError,
            f"Position #{order.lot_position_id} not found.",
        )
        await self._assert_not_the_last_report_of_a_result(file, order, position)
        await self._file_repo.delete(file)
        await self._lots.record_event(
            build_lot_event(
                position.lot_id,
                actor,
                LotEventType.EVIDENCE_FILE_DELETED,
                "order",
                f"Measurement report {file.file_name!r} deleted from production order "
                f"{order.production_order_number}.",
                entity_id=order.id,
                payload={
                    "file_id": file.id,
                    "file_name": file.file_name,
                    "sha256": file.sha256,
                    "size_bytes": file.size_bytes,
                    "uploaded_by_user_id": file.uploaded_by_user_id,
                    "uploaded_at": file.created.isoformat(),
                },
            )
        )

    async def _assert_not_the_last_report_of_a_result(
        self, file: ProductionOrderFile, order: ProductionOrder, position: LotPosition
    ) -> None:
        if not any(
            s.role == StepRole.INSPECTION and s.inspection_method_requires_evidence
            for s in position.steps
        ):
            return
        booked = sum(c.quantity for c in await self._orders.get_completions(order.id))
        if not quantity_gt(booked, 0.0):
            return
        reports = await self._file_repo.get_by_item_id_and_category(
            order.id, ProductionOrderFileCategory.MEASUREMENT_REPORT
        )
        if all(report.id == file.id for report in reports):
            raise LastMeasurementReportError(
                f"File #{file.id} is the only measurement report of production order "
                f"#{order.id}, which has booked inspection results."
            )
