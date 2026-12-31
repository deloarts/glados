"""A record whose stored file is gone, as after a restore of the database
without the files, answers 404 and keeps the storage key to the log."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from src.bootstrap.adapters.outbound.persistence.repositories.admin_settings_repository import (
    SqlAlchemyAdminSettingsRepository,
)
from src.bootstrap.main import app
from src.modules.platform.adapters.inbound.api.deps.services import get_optional_storage_adapter
from src.modules.platform.adapters.outbound.external.storage.local_storage import (
    LocalStorageAdapter,
)
from src.modules.platform.const import API_PUBLIC
from src.modules.platform.domain.entities.admin_settings.branding import AdminBrandingSettings


@pytest.fixture(autouse=True)
def empty_storage(tmp_path: Path) -> Iterator[None]:
    app.dependency_overrides[get_optional_storage_adapter] = lambda: LocalStorageAdapter(
        str(tmp_path)
    )
    yield
    app.dependency_overrides.pop(get_optional_storage_adapter, None)


@pytest.fixture
async def branding(db: Session) -> None:
    await SqlAlchemyAdminSettingsRepository(db).save_branding(
        AdminBrandingSettings(
            id=1,
            app_name="Glados",
            app_description=None,
            footer_text=None,
            logo_url=None,
            favicon_url=None,
            logo_key="public/logo.png",
            favicon_key="public/favicon.png",
            login_background_video_key="public/login-background.webm",
        )
    )
    await db.commit()


@pytest.mark.parametrize("path", ["logo", "favicon", "login-video"])
async def test_a_missing_branding_file_is_not_found(
    branding: None, client: TestClient, path: str
) -> None:
    response = await client.get(f"{API_PUBLIC}/branding/{path}")

    assert response.status_code == 404
    assert response.json()["code"] == "StoredFileNotFoundError"
    assert "public/" not in response.text


async def test_the_manifest_survives_a_missing_favicon(branding: None, client: TestClient) -> None:
    response = await client.get(f"{API_PUBLIC}/branding/manifest.webmanifest")

    assert response.status_code == 200
    assert response.json()["icons"][0]["src"] == "/icons/glados-192.png"
