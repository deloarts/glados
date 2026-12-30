"""Every request field that carries minutes the planner adds up refuses a
value that is negative, endless or longer than a year."""

from typing import Any

import pytest
from pydantic import BaseModel
from pydantic import ValidationError

from src.modules.catalogue.adapters.inbound.api.schemas import fabrication_method_schema
from src.modules.catalogue.adapters.inbound.api.schemas import inspection_method_schema
from src.modules.catalogue.adapters.inbound.api.schemas import made_item_schema
from src.modules.fulfillment.adapters.inbound.api.schemas import production_lot_schema
from src.modules.fulfillment.adapters.inbound.api.schemas import production_order_schema
from src.modules.platform.const import MAX_ESTIMATE_MINUTES

_SCHEMAS = (
    fabrication_method_schema,
    inspection_method_schema,
    made_item_schema,
    production_lot_schema,
    production_order_schema,
)
_MINUTES = (
    "setup_minutes",
    "minutes_per_piece",
    "wait_after_minutes",
    "estimated_duration_minutes",
)


def _models(suffix: str) -> list[type[BaseModel]]:
    return [
        model
        for schema in _SCHEMAS
        for name, model in vars(schema).items()
        if name.endswith(suffix) and isinstance(model, type) and model.__module__ == schema.__name__
    ]


def _minute_fields(suffix: str) -> list[Any]:
    return [
        pytest.param(model, field, id=f"{model.__name__}.{field}")
        for model in _models(suffix)
        for field in model.model_fields
        if field.endswith(_MINUTES)
    ]


def _refused(model: type[BaseModel], field: str, value: object) -> bool:
    try:
        model.model_validate({field: value})
    except ValidationError as error:
        return any(entry["loc"] == (field,) for entry in error.errors())
    return False


def test_the_fields_are_found() -> None:
    assert len(_minute_fields("Request")) >= 16


@pytest.mark.parametrize(("model", "field"), _minute_fields("Request"))
def test_a_request_refuses_minutes_the_planner_cannot_use(
    model: type[BaseModel], field: str
) -> None:
    for value in (-1, float("inf"), float("nan"), MAX_ESTIMATE_MINUTES + 1):
        assert _refused(model, field, value), value
    assert not _refused(model, field, 15)


@pytest.mark.parametrize(("model", "field"), _minute_fields("Response"))
def test_a_response_publishes_no_limit(model: type[BaseModel], field: str) -> None:
    assert "maximum" not in str(model.model_json_schema()["properties"][field])
