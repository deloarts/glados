"""
The Ark services of the release compose file. A mistake here shows only on a
server, as a backup that never runs or a restore that writes elsewhere.
"""

from pathlib import Path
from typing import Any

import pytest
import yaml

RELEASE_COMPOSE = Path(__file__).resolve().parents[3] / "docker-compose.yml"

pytestmark = pytest.mark.skipif(
    not RELEASE_COMPOSE.is_file(), reason="the compose file lies outside the backend"
)


def _compose() -> dict[str, Any]:
    return yaml.safe_load(RELEASE_COMPOSE.read_text())


def test_the_restore_service_runs_the_pinned_image_of_the_ark_service() -> None:
    services = _compose()["services"]
    assert "@sha256:" in services["ark"]["image"]
    assert services["ark-restore"]["image"] == services["ark"]["image"]


@pytest.mark.parametrize("name", ["ark", "ark-restore"])
def test_ark_is_hardened_and_publishes_no_port(name: str) -> None:
    service = _compose()["services"][name]
    assert service["read_only"] is True
    assert service["cap_drop"] == ["ALL"]
    assert service["security_opt"] == ["no-new-privileges:true"]
    assert "ports" not in service
    # The whole env file would hand Ark the app's own secrets.
    assert "env_file" not in service


def test_only_ark_gets_the_keys_that_open_the_backups() -> None:
    """The env file holds every key, so whoever loads it must blank Ark's."""
    services = _compose()["services"]
    loading = {name for name, service in services.items() if "env_file" in service}
    assert loading == {"backend", "maintenance", "postgres"}
    for name in loading:
        environment = services[name]["environment"]
        for key in (
            "ARK_TOKEN_PREVIOUS",
            "ARK_SECRET_KEY",
            "ARK_SECRET_KEY_PREVIOUS",
            "ARK_CLOUD_ACCESS_KEY_ID",
            "ARK_CLOUD_SECRET_ACCESS_KEY",
            "RESTORE_AGE_IDENTITY",
        ):
            assert environment[key] == "", f"{name} can read {key}"
    # The backend needs these two itself.
    assert not {"ARK_TOKEN", "ARK_DB_PASSWORD"} & services["backend"]["environment"].keys()


def test_only_the_restore_may_write_the_files() -> None:
    services = _compose()["services"]
    assert "media:/app/media" in services["backend"]["volumes"]
    assert "media:/sources/local:ro" in services["ark"]["volumes"]
    assert "media:/sources/local" in services["ark-restore"]["volumes"]


def test_the_backend_never_waits_for_a_healthy_ark() -> None:
    """Ark is unhealthy until the backend has configured it."""
    services = _compose()["services"]
    assert services["backend"]["depends_on"]["ark"]["condition"] == "service_started"


def test_the_backup_volume_has_a_fixed_name() -> None:
    assert _compose()["volumes"]["ark_backups"]["name"] == "ark-backups-glados"
