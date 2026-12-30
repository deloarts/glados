"""A stored password or key goes only to the address it was entered for."""

import pytest

from src.modules.platform.application.dto.admin_settings_dto.mail import UpdateMailSettingsCommand
from src.modules.platform.application.use_cases.admin_settings.update_mail_settings import (
    UpdateMailSettings,
)
from src.modules.platform.domain.exceptions import StoredSecretRequiredError
from src.modules.platform.domain.services.settings_rules import SettingsRules
from src.modules.platform.domain.value_objects.permission import Permission
from tests.factories import make_user
from tests.unit.admin_settings.fakes import FakeAdminSettingsRepository
from tests.unit.fakes import FakeUnitOfWork


def _kept(given: str | None, stored: str | None, address: str, stored_address: str) -> str | None:
    return SettingsRules.kept_secret(
        given, stored, address=address, stored_address=stored_address, what="API key"
    )


def test_a_given_secret_wins_at_any_address() -> None:
    assert _kept("new", "old", "https://b.test", "https://a.test") == "new"


def test_an_empty_secret_clears_the_stored_one_at_any_address() -> None:
    assert _kept("", "old", "https://b.test", "https://a.test") == ""


@pytest.mark.parametrize("address", ["https://a.test", "https://a.test/", " https://a.test "])
def test_the_same_address_keeps_the_stored_secret(address: str) -> None:
    assert _kept(None, "old", address, "https://a.test") == "old"


def test_nothing_stored_asks_for_nothing() -> None:
    assert _kept(None, None, "https://b.test", "https://a.test") is None


def test_an_emptied_address_keeps_the_secret_since_nothing_is_sent() -> None:
    assert _kept(None, "old", "", "https://a.test") == "old"


@pytest.mark.parametrize("stored_address", ["https://a.test", ""])
def test_another_address_needs_the_secret_again(stored_address: str) -> None:
    # An address emptied in one save must not open the way for another in the next.
    with pytest.raises(StoredSecretRequiredError, match="Enter the API key again"):
        _kept(None, "old", "https://b.test", stored_address)


class TestUpdateMailSettings:
    def setup_method(self) -> None:
        self.repo = FakeAdminSettingsRepository()
        self.repo.mail.host = "mail.example.test"
        self.repo.mail.password = "stored"

    async def _save(self, host: str, port: int, password: str | None = None) -> None:
        await UpdateMailSettings(self.repo, uow=FakeUnitOfWork()).execute(
            make_user(permissions=[Permission.WRITE_SETTINGS]),
            UpdateMailSettingsCommand(
                enabled=True, host=host, port=port, user="glados", password=password
            ),
        )

    async def test_a_changed_host_without_password_is_refused(self) -> None:
        with pytest.raises(StoredSecretRequiredError):
            await self._save("other.example.test", 587)
        assert self.repo.mail.host == "mail.example.test"

    async def test_a_changed_port_without_password_is_refused(self) -> None:
        with pytest.raises(StoredSecretRequiredError):
            await self._save("mail.example.test", 2525)

    async def test_the_same_host_keeps_the_stored_password(self) -> None:
        await self._save("mail.example.test", 587)
        assert self.repo.mail.password == "stored"

    async def test_a_changed_host_with_a_password_is_saved(self) -> None:
        await self._save("other.example.test", 587, "new")
        assert (self.repo.mail.host, self.repo.mail.password) == ("other.example.test", "new")
