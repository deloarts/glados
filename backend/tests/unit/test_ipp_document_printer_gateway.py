"""
The IPP document gateway puts the requested `sides` into the Print-Job
request, posts to the printer's path, and turns every unreadable answer
into a rejected print. The HTTP round trip and the raw socket are replaced,
so no printer is contacted.
"""

import http.client
import io
import struct
import urllib.error
import urllib.request
from dataclasses import replace
from datetime import date
from typing import Any

import pytest

from src.modules.quality.adapters.outbound.external.printer import ipp_document_printer_gateway
from src.modules.quality.adapters.outbound.external.printer.ipp_document_printer_gateway import (
    IppDocumentPrinterGateway,
)
from src.modules.quality.domain.entities.printer import Printer
from src.modules.quality.domain.errors import PrinterUnreachableError
from src.modules.quality.domain.errors import PrintRejectedError
from src.modules.quality.domain.value_objects.print_classifier import PrintSides
from src.modules.quality.domain.value_objects.printer_kind import PrinterKind


def make_printer(transport: str = "ipp") -> Printer:
    return Printer(
        id=1,
        created=date(2026, 1, 1),
        changed=None,
        changes=[],
        archived=False,
        name="Office printer",
        internal_name=None,
        kind=PrinterKind.IPP_DOCUMENT,
        host="192.0.2.20",
        port=631,
        timeout_seconds=1.0,
        transport=transport,
        ipp_uri_path="/",
        head_dpi=None,
        format_convert_factor=None,
        default_media=None,
        location=None,
        vendor=None,
        model=None,
        firmware=None,
        bought_item_ids=[],
        enabled=True,
        is_default=False,
        note=None,
        creator_id=1,
    )


class RecordingGateway(IppDocumentPrinterGateway):
    def __init__(self, status: int) -> None:
        self.bodies: list[bytes] = []
        self._status = status

    async def _post(
        self, printer: Printer, uri: str, body: bytes
    ) -> tuple[int, list[tuple[str, bytes]]]:
        self.bodies.append(body)
        return self._status, []


@pytest.mark.parametrize(
    ("sides", "encoded"),
    [
        (PrintSides.ONE_SIDED, b"one-sided"),
        (PrintSides.TWO_SIDED_LONG_EDGE, b"two-sided-long-edge"),
    ],
)
async def test_ipp_gateway_sends_the_requested_sides(sides: PrintSides, encoded: bytes) -> None:
    gateway = RecordingGateway(status=0x0000)

    delivery = await gateway.send(make_printer(), b"%PDF-1.7", "application/pdf", 1, sides=sides)

    assert b"\x00\x05sides" + len(encoded).to_bytes(2, "big") + encoded in gateway.bodies[0]
    assert delivery.attributes_substituted is False


async def test_ipp_gateway_reports_substituted_attributes() -> None:
    gateway = RecordingGateway(status=0x0001)

    delivery = await gateway.send(
        make_printer(),
        b"%PDF-1.7",
        "application/pdf",
        1,
        sides=PrintSides.TWO_SIDED_LONG_EDGE,
    )

    assert delivery.attributes_substituted is True


async def test_ipp_gateway_raw_transport_cannot_print_two_sided(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent: list[bytes] = []

    async def fake_send_raw_tcp(printer: Printer, payload: bytes) -> None:
        sent.append(payload)

    monkeypatch.setattr(ipp_document_printer_gateway, "send_raw_tcp", fake_send_raw_tcp)
    gateway = IppDocumentPrinterGateway()

    one_sided = await gateway.send(make_printer("raw"), b"%PDF-1.7", "application/pdf", 2)
    two_sided = await gateway.send(
        make_printer("raw"),
        b"%PDF-1.7",
        "application/pdf",
        1,
        sides=PrintSides.TWO_SIDED_LONG_EDGE,
    )

    assert sent == [b"%PDF-1.7%PDF-1.7", b"%PDF-1.7"]
    assert one_sided.attributes_substituted is False
    assert two_sided.attributes_substituted is True


# ── The HTTP round trip ───────────────────────────────────────────────


def ipp_reply(*attributes: tuple[str, bytes], status: int = 0) -> bytes:
    reply = b"\x02\x00" + struct.pack(">HI", status, 1) + b"\x01"
    for name, value in attributes:
        reply += b"\x21" + struct.pack(">H", len(name)) + name.encode()
        reply += struct.pack(">H", len(value)) + value
    return reply + b"\x03"


class FakeOpener:
    """Answers every request with `answer`, or raises it."""

    def __init__(self, answer: bytes | Exception) -> None:
        self.requests: list[urllib.request.Request] = []
        self._answer = answer

    def open(self, request: urllib.request.Request, timeout: float) -> Any:
        self.requests.append(request)
        if isinstance(self._answer, Exception):
            raise self._answer
        return io.BytesIO(self._answer)


def answer_with(monkeypatch: pytest.MonkeyPatch, answer: bytes | Exception) -> FakeOpener:
    opener = FakeOpener(answer)
    monkeypatch.setattr(ipp_document_printer_gateway, "_OPENER", opener)
    return opener


async def send(printer: Printer) -> None:
    await IppDocumentPrinterGateway().send(printer, b"%PDF-1.7", "application/pdf", 1)


@pytest.mark.parametrize(
    ("path", "url"),
    [
        ("/", "http://192.0.2.20:631/"),
        ("/printers/Hall_1", "http://192.0.2.20:631/printers/Hall_1"),
        # Saved before paths were checked.
        ("ipp/print", "http://192.0.2.20:631/ipp/print"),
    ],
)
async def test_every_request_goes_to_the_printers_path(
    monkeypatch: pytest.MonkeyPatch, path: str, url: str
) -> None:
    opener = answer_with(monkeypatch, ipp_reply(("job-id", struct.pack(">I", 7))))
    printer = replace(make_printer(), ipp_uri_path=path)
    gateway = IppDocumentPrinterGateway()

    await send(printer)
    await gateway.identify(printer)
    await gateway.status(printer)

    assert [r.full_url for r in opener.requests] == [url] * 3
    uri = url.replace("http://192.0.2.20:631", "ipp://192.0.2.20").encode()
    assert all(isinstance(r.data, bytes) and uri in r.data for r in opener.requests)


async def test_a_path_that_looks_like_another_host_stays_on_the_printer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    opener = answer_with(monkeypatch, ipp_reply())

    await send(replace(make_printer(), ipp_uri_path="@169.254.169.254/x"))

    assert opener.requests[0].host == "192.0.2.20:631"


async def test_a_stored_path_that_is_none_is_refused_before_anything_is_sent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    opener = answer_with(monkeypatch, ipp_reply())

    with pytest.raises(PrintRejectedError):
        await send(replace(make_printer(), ipp_uri_path="/ipp print"))

    assert opener.requests == []


async def test_an_http_error_names_the_path(monkeypatch: pytest.MonkeyPatch) -> None:
    refused = urllib.error.HTTPError("http://x", 404, "Not Found", http.client.HTTPMessage(), None)
    answer_with(monkeypatch, refused)

    with pytest.raises(PrinterUnreachableError, match=r"192\.0\.2\.20:631/wrong - .*404"):
        await send(replace(make_printer(), ipp_uri_path="/wrong"))


@pytest.mark.parametrize(
    "answer",
    [
        pytest.param(b"", id="empty"),
        pytest.param(b"\x02\x00", id="shorter than its status"),
        pytest.param(b"\x02\x00\x00\x00", id="a success without a request id"),
        pytest.param(b"<html><body>Printer setup</body></html>", id="a web page"),
        pytest.param(ipp_reply(("job-id", b"\x00\x00\x00\x07"))[:11], id="cut in an attribute"),
        pytest.param(ipp_reply(("job-id", b"\x07")), id="a job id of the wrong length"),
        pytest.param(http.client.BadStatusLine("SSH-2.0"), id="no http at all"),
    ],
)
async def test_an_unreadable_reply_is_a_rejected_print(
    monkeypatch: pytest.MonkeyPatch, answer: bytes | Exception
) -> None:
    answer_with(monkeypatch, answer)

    with pytest.raises(PrintRejectedError, match="unreadable reply"):
        await send(make_printer())


async def test_a_printer_that_hangs_up_is_unreachable(monkeypatch: pytest.MonkeyPatch) -> None:
    answer_with(monkeypatch, http.client.RemoteDisconnected("closed without response"))

    with pytest.raises(PrinterUnreachableError, match="closed without response"):
        await send(make_printer())
