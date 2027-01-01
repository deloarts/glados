"""Reading the sign-in settings where a missing row must not stop a request."""

from src.modules.platform.domain.entities.admin_settings.auth import AdminAuthSettings
from src.modules.platform.infrastructure.config.settings import cfg
from src.modules.platform.ports.outbound.platform_settings_repository import (
    IPlatformSettingsRepository,
)


async def auth_settings_or_directory_off(
    settings: IPlatformSettingsRepository,
) -> AdminAuthSettings:
    """Auth settings, defaulting to LDAP-off if the row was never seeded.

    Login is public and unauthenticated: a missing settings row must degrade
    to "no directory" rather than 500 the way in for everyone. Password
    confirmations on the caller's own account, the rule who may rename an
    account and the host capabilities follow the same rule.
    """
    try:
        return await settings.get_auth()
    except RuntimeError:
        return AdminAuthSettings(
            id=1,
            ldap_enabled=False,
            ldap_host="",
            ldap_port=636,
            ldap_use_ssl=True,
            ldap_start_tls=False,
            ldap_verify_certificate=True,
            ldap_domain="",
            ldap_timeout_seconds=5,
        )


async def minimum_password_length(settings: IPlatformSettingsRepository) -> int:
    """The configured minimum, or the shipped one that the seed also writes if
    the row was never seeded."""
    try:
        return (await settings.get_security()).min_password_length
    except RuntimeError:
        return cfg.security.min_pw_len
