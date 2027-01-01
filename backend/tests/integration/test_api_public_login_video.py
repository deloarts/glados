"""The background video of the login page, which anyone may ask for without a session."""

from collections.abc import AsyncIterator
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from src.bootstrap.adapters.outbound.persistence.repositories.admin_settings_repository import (
    SqlAlchemyAdminSettingsRepository,
)
from src.bootstrap.main import app
from src.modules.platform.adapters.inbound.api.deps.services import get_optional_storage_adapter
from src.modules.platform.const import API_PUBLIC
from src.modules.platform.domain.entities.admin_settings.branding import AdminBrandingSettings
from src.modules.platform.ports.outbound.storage_port import StoredObjectStream

_URL = f"{API_PUBLIC}/branding/login-video"
_KEY = "public/login-background.mp4"


class _StreamOnlyStorage:
    """Hands an object out in chunks. It has no `download`, so reading the
    whole file at once fails the test."""

    async def open_stream(self, key: str) -> StoredObjectStream:
        assert key == _KEY

        async def chunks() -> AsyncIterator[bytes]:
            yield b"first "
            yield b"second"

        return StoredObjectStream(content_type="video/mp4", size=12, chunks=chunks())


@pytest.fixture(autouse=True)
def storage() -> Iterator[None]:
    app.dependency_overrides[get_optional_storage_adapter] = _StreamOnlyStorage
    yield
    app.dependency_overrides.pop(get_optional_storage_adapter, None)


async def _save_branding(db: Session, video_key: str | None) -> None:
    await SqlAlchemyAdminSettingsRepository(db).save_branding(
        AdminBrandingSettings(
            id=1,
            app_name="Glados",
            app_description=None,
            footer_text=None,
            logo_url=None,
            favicon_url=None,
            logo_key=None,
            favicon_key=None,
            login_background_video_key=video_key,
        )
    )
    await db.commit()


async def test_public_login_video_is_streamed_with_its_length_and_type(
    db: Session, client: TestClient
) -> None:
    await _save_branding(db, _KEY)

    response = await client.get(_URL)

    assert response.status_code == 200
    assert response.content == b"first second"
    assert response.headers["content-type"] == "video/mp4"
    assert response.headers["content-length"] == "12"


async def test_public_login_video_without_a_video_answers_404(
    db: Session, client: TestClient
) -> None:
    await _save_branding(db, None)

    response = await client.get(_URL)

    assert response.status_code == 404
