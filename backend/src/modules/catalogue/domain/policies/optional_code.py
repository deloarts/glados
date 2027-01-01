"""
An optional code such as a GTIN or a VAT ID is unique among live rows, and
only NULL is exempt from that. A blank therefore means no code and is stored as
None, otherwise the second row without one would be refused.
"""


def optional_code(value: str | None) -> str | None:
    """The code without surrounding blanks, or None when nothing is left."""
    return (value or "").strip() or None
