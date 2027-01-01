"""
The permission gate of the admin settings use cases. Reading any settings
page needs read:settings, changing one or running an admin operation needs
write:settings, and both raise the same message wherever they are checked.
"""

from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.exceptions import InsufficientPermissionsError
from src.modules.platform.domain.exceptions import StoredSecretRequiredError
from src.modules.platform.domain.value_objects.permission import Permission


class SettingsRules:
    @staticmethod
    def assert_can_read(actor: User) -> None:
        """Raises InsufficientPermissionsError unless the actor holds read:settings."""
        if not actor.has_permission(Permission.READ_SETTINGS):
            raise InsufficientPermissionsError("read:settings permission required.")

    @staticmethod
    def assert_can_write(actor: User) -> None:
        """Raises InsufficientPermissionsError unless the actor holds write:settings."""
        if not actor.has_permission(Permission.WRITE_SETTINGS):
            raise InsufficientPermissionsError("write:settings permission required.")

    @staticmethod
    def kept_secret(
        given: str | None,
        stored: str | None,
        *,
        address: str,
        stored_address: str,
        what: str,
    ) -> str | None:
        """The secret to use for `address`: the given one, else the stored one.

        A stored secret belongs to the address it was entered for. Without this
        check, whoever controls an administrator's session could point the
        settings at a server of their own and read the secret there. An empty
        address receives nothing, so it asks for nothing.

        Raises StoredSecretRequiredError when the stored secret would go to
        another address.
        """
        if given is not None or not stored:
            return given if given is not None else stored
        new = address.strip().rstrip("/")
        if new and new != stored_address.strip().rstrip("/"):
            raise StoredSecretRequiredError(
                f"The address changed, so the stored {what} is not sent there. "
                f"Enter the {what} again."
            )
        return stored
