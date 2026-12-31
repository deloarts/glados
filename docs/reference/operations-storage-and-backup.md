# operations: storage and backup

This file holds the exact behaviour of file storage, the provider switch freeze, how the backend works with Ark, the backup sidecar, what a restore does to the stack, the pre-migration dump and what the VM snapshots add to them. What Ark itself does is specified in [Ark's interface](https://github.com/deloarts/ark/blob/main/docs/interface.md), and the storage model the DELOARTS apps share in [Ark's storage page](https://github.com/deloarts/ark/blob/main/docs/storage.md). The steps themselves and the safety warnings are in [OPERATIONS.md sections 2 to 4](../OPERATIONS.md#2-storage-providers).

- [operations: storage and backup](#operations-storage-and-backup)
  - [1 storage providers](#1-storage-providers)
    - [1.1 startup checks](#11-startup-checks)
  - [2 provider switches](#2-provider-switches)
  - [3 backups through Ark](#3-backups-through-ark)
    - [3.1 the source list](#31-the-source-list)
    - [3.2 the hourly work](#32-the-hourly-work)
    - [3.3 the backup_state table](#33-the-backup_state-table)
    - [3.4 the backup API](#34-the-backup-api)
    - [3.5 keys and startup checks](#35-keys-and-startup-checks)
  - [4 restore](#4-restore)
  - [5 pre-migration dump and migration lock](#5-pre-migration-dump-and-migration-lock)
  - [6 recovery strategy](#6-recovery-strategy)

## 1 storage providers

- The providers are `local` and `s3`. The `s3` provider needs `boto3`, a default dependency imported lazily, so the app starts cleanly with `local`.
- The storage settings row (`admin_storage_settings`, `PUT /api/v1/web/admin/settings/storage`) holds the active provider, `enabled` and `disk_warning_percent`. The connection to the provider comes from `StorageSettings` in `infrastructure/config/settings.py`, read from the `STORAGE__*` env keys, and the factory (`adapters/outbound/external/storage/factory.py`) builds every adapter from it.
- `disk_warning_percent` is checked every 15 minutes (`CheckDiskSpace`) against the disk behind `/` and, with local storage, the one behind `STORAGE__LOCAL_DIR`. The fuller of the two is reported to the alert recipients with its folder, at most once in 24 hours for both together, so a second disk that fills up within that day is not reported on its own. The database volume and an S3 bucket cannot be seen from the backend container, so watch those on the host.
- `GET /storage` and the storage part of `GET /admin/settings` carry the env connection read-only as `connection`: `local_dir`, `endpoint_url`, `bucket`, `region`, `access_key` and `secret_configured`. The secret itself never leaves the env. `PUT /storage` takes no connection fields.
- `STORAGE__PROVIDER` is read only by the settings seed, which writes it into the storage row of a new database. The startup logs when it differs from the database.
- The local provider writes below `STORAGE__LOCAL_DIR`. With `STORAGE__LOCAL_REQUIRE_MOUNT=true`, which the release compose file sets, an upload or a connection test fails with `StorageNotEnabledError` when that directory is not a mount point.
- The S3 adapter always talks to `STORAGE__ENDPOINT_URL`, whose scheme decides between http and https, with `STORAGE__REGION` (`us-east-1` by default) and `STORAGE__BUCKET_NAME` (`objects` by default). The bundled SeaweedFS rejects every bucket but `objects`.
- Presigned URLs are signed for `STORAGE__ENDPOINT_URL`, the stack-internal address, so they are no use to a browser. The frontend never uses them; it loads every file through the backend's authenticated routes. The `url` fields that carry them remain in the `web` API until the storage switch replaces them.
- Every stored object carries the content type of its extension, and a presigned URL repeats that type and asks for a download, except for raster images and PDF, which open in the browser. The frontend container adds a sandboxing policy and `nosniff` to everything under `/objects/` ([installation-deployment.md section 1](installation-deployment.md#1-the-containers-nginx)).

### 1.1 startup checks

- Before anything else, `assert_storage_env_ok` (`infrastructure/config/boot_guard.py`) refuses an S3 connection that is only partly set (endpoint, access key and secret key go together), outside debug mode the sample `STORAGE__SECRET_KEY`, and `LOCAL_STORAGE__BASE_DIR` set without `STORAGE__LOCAL_DIR`.
- After the migrations and the seed, `check_storage_connection` (`bootstrap/storage_check.py`) reads the storage row and refuses to start when its provider is neither `local` nor `s3`, or when it is `s3` and the env has no S3 connection.

## 2 provider switches

Switching providers is frozen (`domain/services/storage_switch.py`). `PUT /storage` with a provider other than the stored one, `POST /storage/migrate` and `POST /storage/migrate/stream` answer `409` with `StorageSwitchFrozenError`; the streaming endpoint answers before it opens a stream. `GET /storage/migrate/status` still answers and reports no running migration. The earlier migration listed the objects once at its start, so an object uploaded, overwritten or deleted while it copied was lost or undone after the switch; the background move per object replaces it.

## 3 backups through Ark

Ark runs as the `ark` service and does the backups, the retention, the restore tests and the restore. The backend tells it where the files are and which settings to use, asks for a dump before a migration, and reads its state. It reaches Ark at `ARK_URL`, which only the compose file sets, with `ARK_TOKEN` as the bearer token. Ark's port is never published. Without `ARK_URL`, which is meant for development, nothing is backed up.

### 3.1 the source list

- The list always holds `db` (the database). It also holds `local`, the path `/sources/local` where the compose file mounts the `media` volume read-only into Ark, or `s3`, the bucket with the connection of the `STORAGE__*` keys, depending on the provider in the storage settings row (`adapters/outbound/external/ark/sources.py`). A provider that is switched off stays listed, since the database keeps naming its files.
- `local` and `s3` are declared `immutable`, because every stored object is written once under a fresh key ([persistence.md](persistence.md)). Ark reports a file whose content changed under the same key as `changed_file`.
- Ark refuses an S3 endpoint on a loopback or link-local address, so a backend that runs on the host with `http://localhost:8333` cannot register its bucket.
- The list carries a generation number, which the backend raises only when an HMAC over the whole list, keyed with the app's own secret, changes. When a restore brought an older generation back, Ark answers `stale_generation` and the backend sends the list again above the generation Ark holds.
- The entrypoint sends the list after the migrations on every start (`python -m src.bootstrap.cli.ark sources`). A failure there is logged and does not stop the start.

### 3.2 the hourly work

`ArkScheduler` (`adapters/outbound/external/schedules/ark_schedule.py`) runs one interval task per worker, and the first worker of each hour does the work (`application/services/hourly_backup_work.py`):

- It sends the source list again, which confirms it. Ark warns when it was not confirmed for two hours.
- It configures an Ark that has no settings yet: with the copy in the database, or with Ark's defaults when there is none. After a restore it sends the copy the restored database brought back, once per restore, so a rebuilt server gets the schedule and retention its administrator had chosen.
- It copies Ark's settings into the database, so a backup carries them.
- It reads Ark's status and mails the alert recipients of the mail settings when a problem of severity `error` appears, and again once a day while any lasts. When the mail reaches none of them, the next hourly check sends it again. An Ark that does not answer counts as the problem `ark_unreachable`. Warnings are shown in the tab and never mailed.

### 3.3 the backup_state table

| Row | Holds |
| --- | ----- |
| `backup_sources` | The generation of the source list and its HMAC |
| `backup_config` | The copy of Ark's schedule and retention, and the restore it was last sent for. It is updated only after Ark accepted the restored settings, so an Ark that does not answer after a restore cannot overwrite them |
| `backup_alerts` | The error codes already reported, the time of the last mail and the last check, and the times of the newest good and the newest failed backup |

`/ready`, the two backup gauges ([operations-monitoring.md](operations-monitoring.md)) and the integrations overview read these rows and never call Ark, so they are up to an hour behind it. A failed restore test or verification does not count as a failed backup. The time of the last good backup stays when Ark no longer names one.

### 3.4 the backup API

The routes are under `/api/v1/web/admin/settings`. Reading needs `read:settings` and everything else `write:settings`.

| Request | Purpose |
| ------- | ------- |
| `GET /backups` | Ark's status, settings, source list, newest runs and kept backups in one answer, or `enabled: false` without `ARK_URL` |
| `PUT /backups/config` | Changes the schedule and the retention; recorded in the settings audit log |
| `POST /backups/runs` | Starts a backup, a restore test or a verification and answers `202` |
| `GET /backups/runs/{run_id}` | One run with its progress |
| `POST /backups/sources/{source_id}/accept-shrink` | Confirms that a source lost files on purpose, after Ark reported `source_shrunk` |
| `POST /backups/cloud/test` | Checks the cloud bucket of Ark's env |

No route downloads or restores a backup.

### 3.5 keys and startup checks

- With `ARK_URL` set, the boot guard (`assert_ark_env_ok`) requires `ARK_TOKEN` and `ARK_DB_PASSWORD` and refuses sample values and an `ARK_TOKEN` under 32 characters, which Ark itself refuses, outside debug mode. The compose file refuses to start without `ARK_TOKEN`, `ARK_SECRET_KEY` and `ARK_DB_PASSWORD`.
- `ARK_SECRET_KEY` encrypts the S3 key pair Ark stores in its state. Only Ark reads it.
- `backend`, `maintenance` and `postgres` load the whole env file, so `docker-compose.yml` blanks the keys only Ark needs for them (`x-ark-only-keys`): `ARK_SECRET_KEY`, the two `_PREVIOUS` values, the key pair of the cloud bucket and `RESTORE_AGE_IDENTITY`. A new secret of Ark belongs in that list too.
- Ark dumps as the role `ark_backup`, which may only read. The entrypoint creates it when it is missing, sets its password to `ARK_DB_PASSWORD` as a SCRAM verifier, so the plaintext never reaches the Postgres log, and grants it `pg_read_all_data`. The user of `DATABASE__URL` must therefore be allowed to create roles. The advisory lock `AdvisoryLockKey.ARK_ROLE` lets containers that start together do this one after the other.
- Ark supports Postgres 18 only and reports any other version as `postgres_unsupported`.
- Nothing in the stack waits for Ark's healthcheck. A new Ark is unhealthy until its first scheduled run has succeeded.

## 4 restore

The operator steps are in [OPERATIONS.md section 4](../OPERATIONS.md#4-restore). `ark-restore` is a one-shot service behind a compose profile of the same name; its steps and variables are specified in [Ark's interface, section 8](https://github.com/deloarts/ark/blob/main/docs/interface.md#8-restore).

- The service exits `0` when nothing is requested or the request already ran, and `1` on any failure.
- It runs as the database owner (`POSTGRES_USER`), since `ark_backup` cannot write, and mounts the `media` volume read-write. For the `s3` provider the compose file fills the destination, `ARK_RESTORE_SOURCE_S3_*`, from the `STORAGE__*` keys, so the files go where Glados reads them, whatever bucket the backup was read from.
- After the swap the database refuses connections until the entrypoint of the backend opens it (`src/bootstrap/cli/ark.py`, `prepare`). The entrypoint opens it only when Ark reports a restore in the state `awaiting_app_start`. A database that is closed for another reason, such as a file restore that failed, stays closed and the backend does not start.
- Redis is not restored. Neither is the `ark_backup` role, which the entrypoint sets up again.

## 5 pre-migration dump and migration lock

- `docker/entrypoint.sh` runs `python -m src.bootstrap.cli.ark prepare` after the out-of-process commands are dispatched and before `alembic upgrade head`. It opens a restored database ([section 4](#4-restore)), sets up the `ark_backup` role ([section 3.5](#35-keys-and-startup-checks)) and takes the dump.
- It compares the revisions in `alembic_version` with the heads of the migration scripts in the image. It asks for a dump only when they differ and the database already holds a table, so neither an up to date database nor the first start on an empty one gets a dump. It does nothing on SQLite.
- When the image has no migration for the database's revision, a newer version has migrated the database. The command then exits `1` without asking for a dump, since such a dump would count as the newest revision and could push out the one needed to go back.
- It waits up to a minute for Ark to answer. Ark then waits for a running backup to end before it dumps, so a nightly run that copies many files delays the start.
- The command exits `1` when Ark does not answer, the dump fails or the database cannot be reached. The entrypoint then stops without migrating, and the container's restart policy retries the start.
- Without `ARK_URL` it refuses to migrate a database that holds data, except in debug mode.
- `GLADOS_SKIP_PRE_MIGRATION_DUMP=true` skips only the dump and migrates with a warning on stderr, on every start while it is set. Any other value, or none, takes the dump.
- The dump holds the database only. Ark keeps the newest one of each of the last `pre_migration_revisions` revisions (5 by default) and does not expire them by age.
- `alembic/env.py` takes the transaction-scoped advisory lock `AdvisoryLockKey.MIGRATION` before Alembic reads the current revision and holds it until the migration transaction commits. A second container that starts meanwhile waits on the lock, then reads the committed revision and has nothing left to do. Every migration runs in that one transaction, so the lock covers all of them. SQLite has no advisory locks and runs single-process, so the lock is skipped there.
- Two containers that start together may both ask for a dump, since the dump runs before the lock. Ark takes one dump after the other.

## 6 recovery strategy

The operator view and the requirements on the snapshots are in [OPERATIONS.md section 3.2](../OPERATIONS.md#32-recovery-strategy).

- Glados ships no WAL archiving and no point-in-time restore of its own. The snapshots of the server's virtual machine fill that role, and Ark's nightly backups ([section 3](#3-backups-through-ark)), copied off the server, are the second path, which does not depend on the virtualisation platform.
- Postgres writes every commit to its write-ahead log in the data directory before it acknowledges it, and replays that log on start. A snapshot that captures the whole data directory at one instant therefore restores to exactly the commits made before that instant, with no hook or pause before the snapshot. A data directory spread over disks that are snapshotted at different moments gives no such guarantee.
- A snapshot holds every Docker volume on the machine: the database, Redis with the events stream, local file storage, the bundled SeaweedFS, the logs and Ark's backups, all from the same moment.
- A storage provider off the machine, such as AWS S3 or a self-hosted object store elsewhere, is not in the snapshot and does not go back with it. Files uploaded after the snapshot stay there unreferenced, and an object deleted after the snapshot is missing unless the provider keeps versions.
