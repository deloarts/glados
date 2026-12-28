"""
The storage connection in the env: StorageSettings, the boot guard that
refuses a broken env, and the startup check that the env reaches the
provider the database names.
"""

import pytest

from src.modules.platform.infrastructure.config.boot_guard import assert_storage_env_ok
from src.modules.platform.infrastructure.config.boot_guard import assert_storage_matches_database
from src.modules.platform.infrastructure.config.settings import RetiredLocalStorageSettings
from src.modules.platform.infrastructure.config.settings import StorageSettings

_SECRET = "a-real-secret-of-sufficient-length"


def s3_env(**overrides: object) -> StorageSettings:
    values: dict[str, object] = {
        "endpoint_url": "http://seaweedfs:8333",
        "access_key": "glados",
        "secret_key": _SECRET,
        "bucket_name": "objects",
    }
    values.update(overrides)
    return StorageSettings.model_validate(values)


class TestStorageSettings:
    def test_defaults_to_local_in_the_media_directory(self) -> None:
        settings = StorageSettings()
        assert settings.provider == "local"
        assert settings.local_dir == "./media"
        assert settings.s3_configured is False

    def test_reads_the_old_provider_name_seaweedfs_as_s3(self) -> None:
        assert StorageSettings.model_validate({"provider": "seaweedfs"}).provider == "s3"

    def test_s3_is_configured_only_with_endpoint_and_both_keys(self) -> None:
        assert s3_env().s3_configured is True
        assert s3_env(secret_key=None).s3_configured is False


class TestAssertStorageEnvOk:
    def test_accepts_an_env_without_s3(self) -> None:
        assert_storage_env_ok(StorageSettings(), RetiredLocalStorageSettings(), debug=False)

    def test_accepts_a_complete_s3_connection(self) -> None:
        assert_storage_env_ok(s3_env(), RetiredLocalStorageSettings(), debug=False)

    def test_refuses_a_partial_s3_connection_and_names_the_missing_key(self) -> None:
        with pytest.raises(RuntimeError, match="STORAGE__SECRET_KEY"):
            assert_storage_env_ok(
                s3_env(secret_key=None), RetiredLocalStorageSettings(), debug=True
            )

    def test_refuses_the_sample_secret_outside_debug(self) -> None:
        with pytest.raises(RuntimeError, match="sample value"):
            assert_storage_env_ok(
                s3_env(secret_key="change_me"), RetiredLocalStorageSettings(), debug=False
            )

    def test_allows_the_sample_secret_in_debug(self) -> None:
        assert_storage_env_ok(
            s3_env(secret_key="change_me"), RetiredLocalStorageSettings(), debug=True
        )

    def test_refuses_the_old_local_key_without_the_new_one(self) -> None:
        retired = RetiredLocalStorageSettings(base_dir="./media")
        with pytest.raises(RuntimeError, match="STORAGE__LOCAL_DIR"):
            assert_storage_env_ok(StorageSettings(), retired, debug=True)

    def test_accepts_the_old_local_key_next_to_the_new_one(self) -> None:
        retired = RetiredLocalStorageSettings(base_dir="./old")
        storage = StorageSettings(local_dir="/app/media")
        assert_storage_env_ok(storage, retired, debug=False)


class TestAssertStorageMatchesDatabase:
    def test_local_needs_no_s3_connection(self) -> None:
        assert_storage_matches_database(StorageSettings(), "local")

    def test_s3_without_an_env_connection_is_refused(self) -> None:
        with pytest.raises(RuntimeError, match="no S3 connection"):
            assert_storage_matches_database(StorageSettings(), "s3")

    def test_an_unknown_provider_such_as_azure_is_refused(self) -> None:
        with pytest.raises(RuntimeError, match="'azure' is no longer supported"):
            assert_storage_matches_database(s3_env(), "azure")

    def test_s3_with_an_env_connection_starts(self) -> None:
        assert_storage_matches_database(s3_env(), "s3")
