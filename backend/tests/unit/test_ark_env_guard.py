"""The boot guard for Ark's env keys and how the flat keys are read."""

import pytest

from src.modules.platform.infrastructure.config.boot_guard import assert_ark_env_ok
from src.modules.platform.infrastructure.config.settings import ArkSettings
from src.modules.platform.infrastructure.config.settings import Settings

URL = "http://ark:8080"


def test_no_url_needs_nothing() -> None:
    assert_ark_env_ok(ArkSettings(), debug=False)


def test_a_complete_connection_passes() -> None:
    assert_ark_env_ok(ArkSettings(url=URL, token="t" * 32, db_password="p" * 32), debug=False)


@pytest.mark.parametrize("debug", [True, False])
def test_the_token_is_always_needed(debug: bool) -> None:
    with pytest.raises(RuntimeError, match="ARK_TOKEN"):
        assert_ark_env_ok(ArkSettings(url=URL, db_password="p" * 32), debug=debug)


def test_the_role_password_is_needed_outside_debug() -> None:
    ark = ArkSettings(url=URL, token="t" * 32)
    assert_ark_env_ok(ark, debug=True)
    with pytest.raises(RuntimeError, match="ARK_DB_PASSWORD"):
        assert_ark_env_ok(ark, debug=False)


@pytest.mark.parametrize(
    ("token", "password", "name"),
    [("change_me", "p" * 32, "ARK_TOKEN"), ("t" * 32, "change_me", "ARK_DB_PASSWORD")],
)
def test_sample_values_are_refused_outside_debug(token: str, password: str, name: str) -> None:
    ark = ArkSettings(url=URL, token=token, db_password=password)
    assert_ark_env_ok(ark, debug=True)
    with pytest.raises(RuntimeError, match=name):
        assert_ark_env_ok(ark, debug=False)


def test_a_token_ark_would_refuse_stops_the_start() -> None:
    ark = ArkSettings(url=URL, token="t" * 31, db_password="p" * 32)
    assert_ark_env_ok(ark, debug=True)
    with pytest.raises(RuntimeError, match="ARK_TOKEN is 31 characters"):
        assert_ark_env_ok(ark, debug=False)


def test_the_flat_env_keys_are_read(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ARK_URL", URL)
    monkeypatch.setenv("ARK_TOKEN", "token")
    monkeypatch.setenv("ARK_DB_PASSWORD", "password")
    assert Settings().ark == ArkSettings(url=URL, token="token", db_password="password")
