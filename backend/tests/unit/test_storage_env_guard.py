"""
The storage connection in the env: StorageSettings, the boot guard that
refuses a broken env, and the startup check that the env reaches the
provider the database names, including the comparison with the connection an
earlier version saved in the database.
"""

import pytest

from src.modules.platform.infrastructure.config.boot_guard import StoredStorageConnection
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


def saved(**overrides: str | None) -> StoredStorageConnection:
    values: dict[str, str | None] = {
        "endpoint_url": "http://seaweedfs:8333",
        "bucket_name": "objects",
        "access_key": "glados",
        "secret_key": _SECRET,
    }
    values.update(overrides)
    return StoredStorageConnection(**values)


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
        assert_storage_matches_database(StorageSettings(), "local", saved())

    def test_s3_without_an_env_connection_is_refused(self) -> None:
        with pytest.raises(RuntimeError, match="no S3 connection"):
            assert_storage_matches_database(StorageSettings(), "s3", None)

    def test_an_unknown_provider_such_as_azure_is_refused(self) -> None:
        with pytest.raises(RuntimeError, match="'azure' is no longer supported"):
            assert_storage_matches_database(s3_env(), "azure", None)

    def test_s3_with_a_matching_saved_connection_starts(self) -> None:
        assert_storage_matches_database(s3_env(), "s3", saved())

    def test_a_trailing_slash_on_the_endpoint_is_no_difference(self) -> None:
        assert_storage_matches_database(
            s3_env(endpoint_url="http://seaweedfs:8333/"), "s3", saved()
        )

    def test_s3_without_a_saved_connection_starts(self) -> None:
        assert_storage_matches_database(
            s3_env(),
            "s3",
            saved(endpoint_url=None, bucket_name=None, access_key=None, secret_key=None),
        )

    @pytest.mark.parametrize(
        ("field", "value", "key"),
        [
            ("endpoint_url", "http://other:8333", "STORAGE__ENDPOINT_URL"),
            ("bucket_name", "another-bucket", "STORAGE__BUCKET_NAME"),
            ("access_key", "someone-else", "STORAGE__ACCESS_KEY"),
            ("secret_key", "another-secret-of-some-length", "STORAGE__SECRET_KEY"),
        ],
    )
    def test_a_differing_part_is_refused_by_its_key_never_its_value(
        self, field: str, value: str, key: str
    ) -> None:
        with pytest.raises(RuntimeError, match=key) as excinfo:
            assert_storage_matches_database(s3_env(), "s3", saved(**{field: value}))
        assert value not in str(excinfo.value)
        assert _SECRET not in str(excinfo.value)
