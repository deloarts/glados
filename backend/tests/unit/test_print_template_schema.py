"""The limits of the numbers a print template and a printer are saved with."""

from typing import Any

import pytest
from pydantic import ValidationError

from src.modules.quality.adapters.inbound.api.schemas.print_template_schema import (
    PrintTemplateUpdateRequest,
)
from src.modules.quality.adapters.inbound.api.schemas.printer_schema import PrinterUpdateRequest


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("copies_fixed", 10_001),
        ("max_copies", 0),
        ("design_dpi", 99),
        ("design_dpi", 1201),
        ("label_width_mm", 0),
        ("label_width_mm", float("inf")),
        ("label_height_mm", float("nan")),
        ("label_height_mm", 2001),
    ],
)
def test_a_print_template_refuses_a_size_nobody_prints(field: str, value: Any) -> None:
    with pytest.raises(ValidationError):
        PrintTemplateUpdateRequest(**{field: value})


@pytest.mark.parametrize("factor", [0, 9])
def test_a_printer_refuses_a_convert_factor_out_of_range(factor: int) -> None:
    with pytest.raises(ValidationError):
        PrinterUpdateRequest(format_convert_factor=factor)


def test_the_sizes_in_use_are_accepted() -> None:
    PrintTemplateUpdateRequest(
        copies_fixed=1, max_copies=50, design_dpi=203, label_width_mm=100, label_height_mm=150
    )
    PrinterUpdateRequest(format_convert_factor=2)
