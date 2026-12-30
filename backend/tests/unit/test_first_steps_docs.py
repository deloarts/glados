"""The recommended groups in docs/reference/first-steps.md name permissions an
administrator types into a new installation, so a renamed one must fail here."""

import re
from pathlib import Path

from src.modules.platform.domain.value_objects.permission import Permission

PAGE = Path(__file__).resolve().parents[3] / "docs" / "reference" / "first-steps.md"


def _groups() -> dict[str, list[str]]:
    rows = re.findall(r"^\| ([A-Z][^|]+?) \| (`[^|]+) \|$", PAGE.read_text(), flags=re.MULTILINE)
    return {name: re.findall(r"`([^`]+)`", permissions) for name, permissions in rows}


def test_every_permission_in_the_recommended_groups_exists() -> None:
    groups = _groups()
    assert {"Administration", "Planning", "Purchasing", "Shop floor"} <= set(groups)
    unknown = {
        name: sorted(set(permissions) - set(Permission.ALL)) for name, permissions in groups.items()
    }
    assert {name: missing for name, missing in unknown.items() if missing} == {}


def test_no_group_names_a_permission_twice() -> None:
    assert [
        n for n, permissions in _groups().items() if len(permissions) != len(set(permissions))
    ] == []
