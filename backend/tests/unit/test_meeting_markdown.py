"""
The Markdown subset of meeting cards against the shared cases in
tests/fixtures/meeting_markdown_cases.json, which the card editor in the
frontend tests against as well: every input normalises to its expected
text, and the expected text normalises to itself.
"""

import json
import time
from pathlib import Path
from typing import Any

import pytest

from src.modules.workspace.domain.services.meeting_markdown import normalise_card_markdown
from src.modules.workspace.domain.services.meeting_markdown import plain_excerpt
from src.modules.workspace.domain.services.meeting_markdown import referenced_ids

_FIXTURES = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "meeting_markdown_cases.json").read_text("utf-8")
)
_USERS = set(_FIXTURES["users"])
_FILES = set(_FIXTURES["files"])


@pytest.mark.parametrize("case", _FIXTURES["cases"], ids=lambda case: case["name"])
def test_meeting_markdown_normalises_each_case(case: dict[str, Any]) -> None:
    result = normalise_card_markdown(case["input"], user_ids=_USERS, file_ids=_FILES)

    assert result.text == case["expected"]
    assert sorted(result.mentioned_user_ids) == case["mentions"]
    assert sorted(result.image_file_ids) == case["images"]


@pytest.mark.parametrize("case", _FIXTURES["cases"], ids=lambda case: case["name"])
def test_meeting_markdown_keeps_the_canonical_form(case: dict[str, Any]) -> None:
    again = normalise_card_markdown(case["expected"], user_ids=_USERS, file_ids=_FILES)

    assert again.text == case["expected"]


def test_meeting_markdown_referenced_ids_name_every_candidate() -> None:
    users, files = referenced_ids("@[A](user:4) ![x](file:7) ![y](https://e.com/a.png)")

    assert users == {4}
    assert files == {7}


def test_meeting_markdown_plain_excerpt_reads_without_markup() -> None:
    bodies = [
        "### Decisions\n\n- Target **9.5 s** stays.",
        "@[Anna Generic](user:2) sends `rev. D`.",
    ]

    assert plain_excerpt(bodies) == "Decisions Target 9.5 s stays. @Anna Generic sends rev. D."
    assert plain_excerpt(["word " * 100], limit=20).endswith("…")
    assert len(plain_excerpt(["word " * 100], limit=20)) == 20


# As many characters as a card body may have.
_LIMIT = 99_000


def _normalise(body: str) -> str:
    return normalise_card_markdown(body, user_ids=_USERS, file_ids=_FILES).text


@pytest.mark.parametrize(
    "body",
    [
        "*a " * (_LIMIT // 3),
        "**a " * (_LIMIT // 4),
        "_a " * (_LIMIT // 3),
        "__a " * (_LIMIT // 4),
        "*a " * (_LIMIT // 3) + "`",
        "*a " * (_LIMIT // 6) + "b* " * (_LIMIT // 6),
        "### a" + " " * _LIMIT + "b",
        "|-|-" + " " * _LIMIT + "x",
    ],
    ids=["em", "strong", "_em", "__strong", "backtick", "half closed", "heading gap", "table gap"],
)
def test_meeting_markdown_normalises_unusual_text_in_linear_time(body: str) -> None:
    start = time.perf_counter()

    _normalise(body)

    # Each took between 45 seconds and many minutes while the time grew
    # with the square of the length.
    assert time.perf_counter() - start < 5


def test_meeting_markdown_plain_excerpt_of_unclosed_markers_takes_linear_time() -> None:
    start = time.perf_counter()

    plain_excerpt(["*a " * (_LIMIT // 3)])

    assert time.perf_counter() - start < 5


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("### a ##", "### a"),
        ("### a#", "### a#"),
        ("### #", "### #"),
        ("###  #", "### #"),
        ("### a # b ##", "### a # b"),
    ],
)
def test_meeting_markdown_heading_drops_only_separate_closing_hashes(
    line: str, expected: str
) -> None:
    assert _normalise(line) == expected


@pytest.mark.parametrize(
    ("line", "is_delimiter"),
    [("|-|-|", True), (":-:|--", True), ("|a|b|", False), ("-", False)],
)
def test_meeting_markdown_escapes_a_line_that_would_make_a_table(
    line: str, is_delimiter: bool
) -> None:
    assert ("\\|" in _normalise(line)) is is_delimiter


def test_meeting_markdown_emphasis_after_a_link_with_a_lone_backtick_stays_literal() -> None:
    body = "*a [x ` y](http://u) *b c* ` d"

    text = _normalise(body)

    assert "\\*b c\\*" in text
    assert _normalise(text) == text
