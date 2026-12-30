"""The timeline entry of a changed inspection method, shared by the use case
that edits one step and the one that saves the whole structure.
"""

from src.modules.catalogue.domain.entities.inspection_method import InspectionMethod
from src.modules.fulfillment.domain.entities.lot_event import LotEvent
from src.modules.fulfillment.domain.entities.lot_step import LotStep
from src.modules.fulfillment.domain.services.lot_event_service import build_lot_event
from src.modules.fulfillment.domain.value_objects.lot_event_type import LotEventType
from src.modules.platform.domain.entities.user import User
from src.modules.platform.infrastructure.label_languages import resolve_label


def inspection_method_changed_event(
    actor: User, step: LotStep, new_method: InspectionMethod
) -> LotEvent:
    """Built while `step` still holds the old method. Names both, since the
    step itself only keeps the new one."""
    old_name = resolve_label(step.inspection_method_name)
    new_name = resolve_label(new_method.name)
    return build_lot_event(
        step.lot_id,
        actor,
        LotEventType.STEP_UPDATED,
        "step",
        f"Step #{step.id}: inspection method changed from {old_name!r} to {new_name!r}.",
        entity_id=step.id,
        payload={
            "old_inspection_method_id": step.inspection_method_id,
            "old_inspection_method_name": old_name,
            "new_inspection_method_id": new_method.id,
            "new_inspection_method_name": new_name,
        },
    )
