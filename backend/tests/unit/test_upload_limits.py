"""An upload route's body limit leaves room for the multipart envelope, so a
file exactly at its own limit passes (tests/integration/test_api_body_limit.py
checks the routes)."""

from src.modules.platform.adapters.inbound.api.upload_limits import upload_body_limit


def test_the_envelope_fits_on_top_of_the_largest_file() -> None:
    assert upload_body_limit(5 * 1024 * 1024) == 6 * 1024 * 1024
