"""Startup guard for production signing, encryption and backup keys, for
the initial admin and database passwords, for the S3 secret of the bundled
SeaweedFS, for the storage connection in the env, and for the keys of Ark, the
backup sidecar.

Pure helper so the check is unit-testable without running the lifespan
(the integration suite deliberately skips the lifespan entirely).
"""

from dataclasses import dataclass
from urllib.parse import urlsplit

from src.modules.platform.domain.value_objects.storage_provider import StorageProvider
from src.modules.platform.infrastructure.config.settings import ArkSettings
from src.modules.platform.infrastructure.config.settings import InitSettings
from src.modules.platform.infrastructure.config.settings import RetiredLocalStorageSettings
from src.modules.platform.infrastructure.config.settings import SecuritySettings
from src.modules.platform.infrastructure.config.settings import StorageSettings

# Values shipped by .env.example / dev docs. A production process must
# never run with any of these, or with two keys set to the same value.
_INSECURE_PLACEHOLDERS = frozenset(
    {
        "dev-insecure-change-me-in-production",
        "change_me",
    }
)

# The shortest key a production process accepts, in characters. The signing
# keys are HMAC-SHA256 keys, which RFC 7518 wants at least 256 bits long, and
# the encryption and backup keys are stretched by HKDF-SHA256 into 256-bit
# keys, which cannot be stronger than their input. `openssl rand -hex 32`
# gives 64 characters and comfortably passes.
MIN_KEY_LENGTH = 32

# The shortest initial admin password a production process accepts. The
# system account it belongs to holds every permission and is reset to this
# value on every start; the stack env script generates 24 characters.
MIN_INIT_PASSWORD_LENGTH = 12

# The shortest S3 secret of the bundled SeaweedFS a production process
# accepts. nginx serves the storage's S3 API under /objects/ on the public
# hostname, so anyone who knows the secret can list and read every stored
# file; the stack env script generates 32 characters.
MIN_SEAWEEDFS_SECRET_LENGTH = 24


def _assert_long_enough(env_name: str, value: str) -> None:
    if len(value) < MIN_KEY_LENGTH:
        raise RuntimeError(
            f"{env_name} is {len(value)} characters long; production needs at least"
            f" {MIN_KEY_LENGTH}. Generate one with `openssl rand -hex 32`."
        )


def assert_production_secrets_ok(security: SecuritySettings, *, debug: bool) -> None:
    """Refuse to boot a non-debug process with missing, placeholder, short or
    reused keys.

    Debug mode keeps the existing dev-ergonomics carve-out: no checks.
    Raises RuntimeError with a message naming the offending key so an
    operator knows which one to rotate.
    """
    if debug:
        return
    if security.secret_key_persistent in _INSECURE_PLACEHOLDERS:
        raise RuntimeError(
            "SECURITY__SECRET_KEY_PERSISTENT must be set to a strong secret in production."
        )
    if security.secret_key_non_persistent in _INSECURE_PLACEHOLDERS:
        raise RuntimeError(
            "SECURITY__SECRET_KEY_NON_PERSISTENT must be set to a strong secret in production."
        )
    _assert_long_enough("SECURITY__SECRET_KEY_PERSISTENT", security.secret_key_persistent)
    _assert_long_enough("SECURITY__SECRET_KEY_NON_PERSISTENT", security.secret_key_non_persistent)
    if security.secret_key_persistent == security.secret_key_non_persistent:
        raise RuntimeError(
            "SECURITY__SECRET_KEY_PERSISTENT and SECURITY__SECRET_KEY_NON_PERSISTENT must"
            " differ: equal keys defeat the persistent/non-persistent token isolation."
        )
    if not security.encryption_key or security.encryption_key in _INSECURE_PLACEHOLDERS:
        raise RuntimeError("SECURITY__ENCRYPTION_KEY must be set to a strong secret in production.")
    _assert_long_enough("SECURITY__ENCRYPTION_KEY", security.encryption_key)
    if security.encryption_key in (
        security.secret_key_persistent,
        security.secret_key_non_persistent,
    ):
        raise RuntimeError(
            "SECURITY__ENCRYPTION_KEY must differ from both signing keys: rotating a signing"
            " key would otherwise make every stored secret unreadable."
        )
    _assert_backup_key_ok(security)


def _assert_backup_key_ok(security: SecuritySettings) -> None:
    """The backup key is optional, since a deployment may leave backups off,
    and without it the backup job refuses to run instead. Once set, it must
    be a real secret of its own: an archive encrypted with the key of the
    secrets inside it, or with a signing key, would travel with that key."""
    backup_key = security.backup_encryption_key
    if backup_key is None:
        return
    if not backup_key or backup_key in _INSECURE_PLACEHOLDERS:
        raise RuntimeError(
            "SECURITY__BACKUP_ENCRYPTION_KEY must be a strong secret in production, or unset."
        )
    _assert_long_enough("SECURITY__BACKUP_ENCRYPTION_KEY", backup_key)
    if backup_key in (
        security.encryption_key,
        security.secret_key_persistent,
        security.secret_key_non_persistent,
    ):
        raise RuntimeError(
            "SECURITY__BACKUP_ENCRYPTION_KEY must differ from SECURITY__ENCRYPTION_KEY and"
            " both signing keys, so a backup never carries the key that opens it."
        )


def assert_production_credentials_ok(init: InitSettings, database_url: str, *, debug: bool) -> None:
    """Refuse to boot a non-debug process whose initial admin password is a
    placeholder or short, or whose database password is a placeholder.

    The values in .env.example are public, so a deployment copied from it
    would otherwise run its system account, which holds every permission,
    with a password anyone can read in the repository."""
    if debug:
        return
    if init.password in _INSECURE_PLACEHOLDERS or len(init.password) < MIN_INIT_PASSWORD_LENGTH:
        raise RuntimeError(
            f"INIT__PASSWORD must be a strong password of at least {MIN_INIT_PASSWORD_LENGTH}"
            " characters in production, not the sample value."
        )
    if (urlsplit(database_url).password or "") in _INSECURE_PLACEHOLDERS:
        raise RuntimeError(
            "The password in DATABASE__URL is the sample value; set a strong one for both"
            " DATABASE__URL and POSTGRES_PASSWORD."
        )


# The host name of the bundled SeaweedFS inside the stack network.
_BUNDLED_STORAGE_HOST = "seaweedfs"


def assert_bundled_storage_secret_ok(
    storage: StorageSettings, compose_profiles: str, *, debug: bool
) -> None:
    """Refuse to boot a non-debug process next to a bundled SeaweedFS whose S3
    secret is empty, the sample value or short.

    The bundled SeaweedFS is started with the STORAGE__ key pair, so its
    secret is `STORAGE__SECRET_KEY`. The check applies when COMPOSE_PROFILES
    names `seaweedfs`, or when the endpoint is the bundled SeaweedFS, which
    also covers a stack started with `--profile seaweedfs` on the command
    line. Without a secret SeaweedFS runs its S3 API without authentication,
    and nginx forwards /objects/ to it on the public hostname, so an empty or
    public secret opens every stored file to anyone. The stack's own
    `seaweedfs-check` service refuses the same values."""
    if debug:
        return
    profiles = {name.strip() for name in compose_profiles.split(",")}
    host = urlsplit(storage.endpoint_url).hostname if storage.endpoint_url else None
    if "seaweedfs" not in profiles and host != _BUNDLED_STORAGE_HOST:
        return
    secret_key = storage.secret_key or ""
    if secret_key in _INSECURE_PLACEHOLDERS or len(secret_key) < MIN_SEAWEEDFS_SECRET_LENGTH:
        raise RuntimeError(
            "STORAGE__SECRET_KEY must be a strong secret of at least"
            f" {MIN_SEAWEEDFS_SECRET_LENGTH} characters when the bundled SeaweedFS runs,"
            " not empty and not the sample value. Generate one with `openssl rand -hex 32`."
        )


_S3_KEYS = ("STORAGE__ENDPOINT_URL", "STORAGE__ACCESS_KEY", "STORAGE__SECRET_KEY")


def assert_storage_env_ok(
    storage: StorageSettings, retired: RetiredLocalStorageSettings, *, debug: bool
) -> None:
    """Refuse an S3 connection that is only partly set, a sample S3 secret
    outside debug, and an env file that still sets `LOCAL_STORAGE__BASE_DIR`
    without `STORAGE__LOCAL_DIR`.

    The first and the last apply in debug as well, because both would make
    the backend read and write somewhere other than the operator meant."""
    if retired.base_dir is not None and "local_dir" not in storage.model_fields_set:
        raise RuntimeError(
            "LOCAL_STORAGE__BASE_DIR is no longer read; rename it to STORAGE__LOCAL_DIR."
        )
    values = (storage.endpoint_url, storage.access_key, storage.secret_key)
    if any(values) and not all(values):
        missing = ", ".join(key for key, value in zip(_S3_KEYS, values, strict=True) if not value)
        raise RuntimeError(
            f"The S3 storage connection is only partly set; also set {missing}, or unset"
            f" all of {', '.join(_S3_KEYS)}."
        )
    if not debug and storage.secret_key in _INSECURE_PLACEHOLDERS:
        raise RuntimeError("STORAGE__SECRET_KEY must not be the sample value in production.")


def assert_ark_env_ok(ark: ArkSettings, *, debug: bool) -> None:
    """Refuse an ARK_URL without the token Ark asks for, and outside debug
    also without the password of its database role or with a sample value.
    A server without ARK_URL makes no backups; the startup warns about it."""
    if not ark.enabled:
        return
    if not ark.token:
        raise RuntimeError("ARK_URL is set, but ARK_TOKEN is not.")
    if debug:
        return
    if not ark.db_password:
        raise RuntimeError("ARK_URL is set, but ARK_DB_PASSWORD is not.")
    for name, value in (("ARK_TOKEN", ark.token), ("ARK_DB_PASSWORD", ark.db_password)):
        if value in _INSECURE_PLACEHOLDERS:
            raise RuntimeError(f"{name} must not be the sample value in production.")


@dataclass(frozen=True)
class StoredStorageConnection:
    """The S3 connection an earlier version kept in the storage settings
    row. Read once at startup, so an upgrade can only proceed when the env
    holds the same connection; the columns are dropped in a later release."""

    endpoint_url: str | None
    bucket_name: str | None
    access_key: str | None
    secret_key: str | None


def assert_storage_matches_database(
    storage: StorageSettings, provider: str, stored: StoredStorageConnection | None
) -> None:
    """Refuse to start when the provider the database names cannot be
    reached with the env connection.

    An `s3` provider needs the S3 connection in the env. When the database
    still holds the connection an earlier version saved, every part of it
    that is set must match the env, so a wrong bucket or endpoint is caught
    before any file is written to it. Messages name the key that differs,
    never a value."""
    if provider == StorageProvider.LOCAL:
        return
    if provider != StorageProvider.S3:
        raise RuntimeError(
            f"The storage provider {provider!r} is no longer supported; only local and s3"
            " are. Move the files to one of them with the previous version first."
        )
    if not storage.s3_configured:
        raise RuntimeError(
            "The storage provider is s3, but the env has no S3 connection. Set"
            f" {', '.join(_S3_KEYS)}, STORAGE__BUCKET_NAME and STORAGE__REGION to the values"
            " the Storage tab showed before the update (docs/OPERATIONS.md section 2)."
        )
    if stored is None:
        return
    pairs = (
        ("STORAGE__ENDPOINT_URL", _endpoint(stored.endpoint_url), _endpoint(storage.endpoint_url)),
        ("STORAGE__BUCKET_NAME", stored.bucket_name, storage.bucket_name),
        ("STORAGE__ACCESS_KEY", stored.access_key, storage.access_key),
        ("STORAGE__SECRET_KEY", stored.secret_key, storage.secret_key),
    )
    differing = [key for key, saved, env in pairs if saved and saved != env]
    if differing:
        raise RuntimeError(
            f"{', '.join(differing)} in the env differs from the storage connection saved in"
            " the database by the previous version. Set the env to the saved connection, or"
            " the backend would read and write files somewhere else."
        )


def _endpoint(url: str | None) -> str | None:
    return url.rstrip("/") if url else url
