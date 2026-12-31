# operations

This guide is the runbook for a running Glados deployment: where the data lives, file storage, backup and restore, the recovery commands, Portainer specifics and monitoring. Installing and upgrading are in [INSTALLATION.md](INSTALLATION.md). Each section keeps the commands an operator types and links to a reference file for the internals. The commands use the production compose file; on a development stack, write `docker compose -f docker-compose.dev.yml` in place of `docker compose`. The restore in [section 4](#4-restore) needs the production file, because the development stack has no `ark-restore`.

- [operations](#operations)
  - [1 named volumes](#1-named-volumes)
  - [2 storage providers](#2-storage-providers)
    - [2.1 provider configuration](#21-provider-configuration)
    - [2.2 switching providers](#22-switching-providers)
  - [3 backup](#3-backup)
    - [3.1 pre-migration dump](#31-pre-migration-dump)
    - [3.2 recovery strategy](#32-recovery-strategy)
    - [3.3 encryption](#33-encryption)
    - [3.4 copies off the server](#34-copies-off-the-server)
    - [3.5 how long deleted data stays in the backups](#35-how-long-deleted-data-stays-in-the-backups)
  - [4 restore](#4-restore)
    - [4.1 restoring a backup](#41-restoring-a-backup)
    - [4.2 after a lost server](#42-after-a-lost-server)
    - [4.3 undoing an update](#43-undoing-an-update)
  - [5 recovery commands](#5-recovery-commands)
    - [5.1 re-enabling password sign-in](#51-re-enabling-password-sign-in)
    - [5.2 resetting a user's 2FA](#52-resetting-a-users-2fa)
      - [5.2.1 resetting the system user's 2FA](#521-resetting-the-system-users-2fa)
      - [5.2.2 removing a user's passkeys](#522-removing-a-users-passkeys)
    - [5.3 releasing login lockouts](#53-releasing-login-lockouts)
    - [5.4 SMTP certificate verification](#54-smtp-certificate-verification)
    - [5.5 LDAP certificate verification](#55-ldap-certificate-verification)
    - [5.6 private webhook targets](#56-private-webhook-targets)
    - [5.7 database console (pgadmin)](#57-database-console-pgadmin)
    - [5.8 replaying dead-lettered events](#58-replaying-dead-lettered-events)
    - [5.9 lifecycle drift report](#59-lifecycle-drift-report)
    - [5.10 lifecycle repair](#510-lifecycle-repair)
    - [5.11 republishing events after a Redis loss](#511-republishing-events-after-a-redis-loss)
  - [6 portainer notes](#6-portainer-notes)
    - [6.1 maintenance container](#61-maintenance-container)
  - [7 monitoring & logs](#7-monitoring--logs)
    - [7.1 logs](#71-logs)
    - [7.2 endpoints](#72-endpoints)
    - [7.3 metrics](#73-metrics)
    - [7.4 prometheus multiprocess mode](#74-prometheus-multiprocess-mode)
    - [7.5 worker processes and restarts](#75-worker-processes-and-restarts)
    - [7.6 database connections and timeouts](#76-database-connections-and-timeouts)
  - [8 PDM synchronisation](#8-pdm-synchronisation)

## 1 named volumes

All persistent data lives in Docker named volumes under `/var/lib/docker/volumes/<name>/_data` on the host. Portainer lists them under Volumes like any other Docker volume.

| Volume              | Contents                                                                 |
| ------------------- | ------------------------------------------------------------------------ |
| `glados_postgres18` | PostgreSQL 18 data                                                       |
| `glados_redis`      | Redis AOF persistence                                                    |
| `glados_seaweedfs`  | SeaweedFS object data (with `--profile seaweedfs`)                       |
| `glados_pgadmin`    | pgAdmin settings and registered servers (with `--profile pgadmin`)       |
| `glados_media`      | Uploaded files (with local storage)                                      |
| `glados_logs`       | Application logs                                                         |
| `ark-backups-glados` | Every backup and pre-migration dump Ark keeps ([3](#3-backup)). The name is fixed, without the project prefix, so a sync container can mount it |
| `glados_ark_state`  | Ark's own state: its settings, the run history and the restore journal   |

## 2 storage providers

Uploaded files go to one of two providers. Which one is active is kept in the database; how to reach it comes from the env file only. **Settings → Storage and Backup** shows both read-only, never the secret key, and the connection can only be changed by editing the env file (in Portainer, the stack env) and redeploying.

| Provider | Best for                                                                      |
| -------- | ----------------------------------------------------------------------------- |
| `local`  | Single-host deployments: files in the `media` volume                          |
| `s3`     | The bundled SeaweedFS, or another S3 service such as AWS S3, hosted or self-hosted |

Background: [reference/operations-storage-and-backup.md](reference/operations-storage-and-backup.md).

### 2.1 provider configuration

`STORAGE__PROVIDER` (`local` or `s3`, `local` by default) only decides the provider of a new database. An existing database keeps its own, and the backend log says when the two differ.

**`local`.** Files go to `STORAGE__LOCAL_DIR`. The release compose file sets it to `/app/media`, the `media` volume, together with `STORAGE__LOCAL_REQUIRE_MOUNT=true`, so the backend refuses to write files into the container's own layer if the volume is missing. Nothing needs setting in the env file.

In a new installation file storage is off until an administrator switches **Enabled** on under **Settings → Storage and Backup**.

**`s3` with the bundled SeaweedFS.** Start the stack with `--profile seaweedfs` (or add `seaweedfs` to `COMPOSE_PROFILES`) and set these keys. The SeaweedFS container is started with the same `STORAGE__ACCESS_KEY` and `STORAGE__SECRET_KEY` the backend connects with, so the pair is set once. The secret needs at least 24 characters and must not be the sample value; the one-shot `seaweedfs-check` service and the backend refuse to start otherwise, since without a secret SeaweedFS serves its S3 API without authentication. The container creates the bucket `objects` on first start and rejects every other bucket.

| Key                     | Value                                                  |
| ----------------------- | ------------------------------------------------------ |
| `STORAGE__ENDPOINT_URL` | `http://seaweedfs:8333`, the stack-internal S3 API     |
| `STORAGE__ACCESS_KEY`   | any name, for example `glados`                         |
| `STORAGE__SECRET_KEY`   | a strong secret, for example from `openssl rand -hex 32` |
| `STORAGE__BUCKET_NAME`  | `objects` (the default)                                |

**`s3` with another service.** Set `STORAGE__ENDPOINT_URL` to the service's URL (for AWS, `https://s3.<region>.amazonaws.com`), `STORAGE__ACCESS_KEY` and `STORAGE__SECRET_KEY` to its key pair, `STORAGE__BUCKET_NAME` to the bucket and `STORAGE__REGION` to its region (`us-east-1` by default). The endpoint's scheme decides between http and https.

The endpoint and the key pair are set together or not at all; the backend refuses to start with only part of them, and outside debug mode with the sample secret. It also refuses to start when the database names `s3` and the env has no S3 connection.

**Upgrading from a version that kept the connection in the database.** Before updating the stack, copy the values Settings → Storage shows there (endpoint, bucket, access key, region) into the `STORAGE__*` keys, and the secret key as well. For the bundled SeaweedFS, move the values of `SEAWEEDFS_ACCESS_KEY` and `SEAWEEDFS_SECRET_KEY` to `STORAGE__ACCESS_KEY` and `STORAGE__SECRET_KEY` and remove the old keys: the stack no longer reads them, and SeaweedFS starts with the `STORAGE__` pair. The update removes the saved connection from the database without comparing it with the env, so check the bucket and the endpoint before you update. `LOCAL_STORAGE__BASE_DIR` is no longer read; the backend refuses to start while it is set without `STORAGE__LOCAL_DIR`. The value `seaweedfs` of the provider becomes `s3`. An installation on Azure Blob Storage, which is no longer supported, must move its files to `local` or `s3` with the previous version first.

### 2.2 switching providers

Switching to another provider is not available in this version: the Storage and Backup tab shows the provider without a choice, and the API refuses a provider change and the old migration with `409 StorageSwitchFrozenError`. The earlier migration copied a list of files taken once at its start, so a file uploaded while it ran stayed behind on the old provider and was lost after the switch. A later version brings a switch that moves the files safely in the background. A new installation picks its provider with `STORAGE__PROVIDER`.

Background: [reference/operations-storage-and-backup.md](reference/operations-storage-and-backup.md).

## 3 backup

[Ark](https://github.com/deloarts/ark), the backup sidecar the DELOARTS web apps share, backs Glados up. It runs as the `ark` service of the stack and needs no cron job and no shell:

- **Every night** it dumps the database and copies the uploaded files, from the `media` volume or the S3 bucket, into the `ark-backups-glados` volume. Every file is stored once however many backups name it, so a backup only grows by what is new.
- **Once a week** it restores the newest backup into a throwaway database to prove that it works.
- **Before every migration** it takes a dump of its own ([3.1](#31-pre-migration-dump)).

**Keys.** `ARK_TOKEN`, `ARK_SECRET_KEY` and `ARK_DB_PASSWORD` are required, each at least 32 random characters and different from the others (`openssl rand -hex 32`). `scripts/create_stack_env.py` generates them. The compose file sets `ARK_URL` for the backend. Keep all of them in a password manager with the rest of the env file.

**The tab.** **Settings → Storage and Backup** shows Ark's state and problems, the last backup and restore test, the next run and the kept backups. **Back Up Now**, **Test Restore** and **Verify Backups** start a run at once. Users with `write:settings` change the schedule and the retention there:

| Setting | Default |
| ------- | ------- |
| Hour of the nightly backup, in UTC | 03:00 |
| Days a backup is kept | 14 |
| Backups that are always kept, whatever their age | 7 |
| Database versions whose pre-migration dump is kept | 5 |
| Weekday of the restore test | Sunday |

Encryption and the cloud copy are set in the env file only, and the tab shows them read-only.

**Problems.** The backend asks Ark for its state once an hour. When Ark reports an error, or does not answer, the alert recipients of the mail settings get a mail, and again each day while it lasts. `/ready` lists the same errors under `warnings` ([7.2](#72-endpoints)). A new installation reports `backup_too_old` until its first nightly run has succeeded; Ark makes up for a missed run two minutes after it starts, so this normally clears within minutes in the tab, and in `/ready` with the next hourly check.

> [!IMPORTANT]
> **A backup on the same server is not enough.** The volume is on the disk
> of the server it protects. Copy it to another machine, and let that machine
> check the copy every day ([3.4](#34-copies-off-the-server)).

> [!IMPORTANT]
> **Back up the encryption key too.** Secrets in the database (SMTP and PDM
> credentials, users' time-tracking credentials, webhook signing secrets,
> users' TOTP secrets) are encrypted with `SECURITY__ENCRYPTION_KEY`. A
> backup restored under a different key loads them as unset: an admin has to
> re-enter the credentials, recreate the webhook subscriptions and reset 2FA
> for every enrolled user, who are locked out until then, and every user has
> to enter their time-tracking credentials again. Keep a copy of the env
> file, but store it apart from the backups, so one stolen backup does not
> hold both the ciphertext and the key. The design is in
> [ADR 0005](adr/0005-secret-encryption-at-rest.md).
>
> To rotate the key, move the current value to
> `SECURITY__ENCRYPTION_KEY_PREVIOUS`, set a new `SECURITY__ENCRYPTION_KEY`
> and restart. The backend re-encrypts every stored secret on start and
> recomputes the time-tracking user fingerprints derived from the key, after
> which the previous key can be removed. Backups taken before the rotation
> still need the old key.

Rotating Ark's own keys is described in [Ark's operations guide, section 8](https://github.com/deloarts/ark/blob/main/docs/OPERATIONS.md#8-rotating-tokens-passwords-and-keys).

Background: [reference/operations-storage-and-backup.md section 3](reference/operations-storage-and-backup.md#3-backups-through-ark) and [ADR 0016](adr/0016-backups-through-ark.md).

### 3.1 pre-migration dump

Before the backend applies pending migrations on start, it asks Ark for a dump of the database and waits for it. The dump appears in the tab's list like every other backup, and Ark keeps the newest one of each of the last five database versions. A start without pending migrations, and the first start on an empty database, take no dump.

When Ark does not answer or the dump fails, for example on a full disk, the backend refuses to migrate and does not start; its log names the cause. Fix the cause and start it again. When the backend's log stops at "Asking Ark for a pre-migration dump" for much longer than a backup takes, restart the `ark` container; the backend then stops and tries again. To migrate without the dump after taking a backup by other means, set `GLADOS_SKIP_PRE_MIGRATION_DUMP=true` for that start and remove it again afterwards, since it applies to every start while it is set.

Two backends that start at the same time never migrate together: the second waits for the first and then finds nothing left to do.

A migration that fails changes nothing, since all pending migrations run in one transaction. To go back after a migration that succeeded, follow [4.3](#43-undoing-an-update).

Background: [reference/operations-storage-and-backup.md section 5](reference/operations-storage-and-backup.md#5-pre-migration-dump-and-migration-lock).

### 3.2 recovery strategy

The point-in-time recovery of a Glados server is the snapshot of its virtual machine, which the IT takes outside Glados. Restoring a snapshot puts the whole server back to the moment it was taken. Ark's nightly backups ([3](#3-backup)), copied to another machine ([3.4](#34-copies-off-the-server)), are the second, independent path: they restore the database and the files on any machine, also when the snapshots are lost ([4.2](#42-after-a-lost-server)).

The snapshots must guarantee:

- **One atomic snapshot of the whole disk Postgres writes to.** Such a snapshot is crash-consistent: a restored machine starts like after a power cut, and Postgres comes up with every transaction committed before the snapshot. When the machine has several disks, they are snapshotted together at the same instant.
- **Storage off the virtualisation host.** The snapshots are stored or replicated where a failure of the host or its storage cannot take them along with the machine.
- **A frequency that matches the acceptable data loss.** The snapshot interval is the recovery point: a restore loses everything written since the last snapshot.
- **A tested restore.** A snapshot has been restored at least once, for example onto the staging server, and Glados started and served from it.

After restoring a snapshot, run a PDM poll before users create items again, as after restoring a backup ([4.1](#41-restoring-a-backup)), since the number counters went back with the database.

Background: [reference/operations-storage-and-backup.md section 6](reference/operations-storage-and-backup.md#6-recovery-strategy).

### 3.3 encryption

> [!WARNING]
> **Backups are not encrypted unless you set `ARK_AGE_RECIPIENT`.** Whoever
> can read the backup folder, or a copy of it, can read the whole database,
> apart from the secrets encrypted with `SECURITY__ENCRYPTION_KEY`, and every
> uploaded file.

Ark encrypts with an [age](https://age-encryption.org) key pair and holds only the public half, so the server writes backups it cannot read itself:

1. On a trusted machine, never on the server, run `age-keygen -o ark-identity.txt`. It prints the public key, `age1…`.
2. Set `ARK_AGE_RECIPIENT` to the public key and update the stack. The next run stores every file again in encrypted form; older backups stay as they are until they expire.
3. Keep `ark-identity.txt` in the password manager and a second copy offline. **Without it nobody can restore an encrypted backup.**

The tab shows whether encryption is on, and which backups are encrypted. The cloud copy requires encryption.

### 3.4 copies off the server

**A second machine.** Sync the `ark-backups-glados` volume one way to a NAS or another server, ideally in another building. Ignore `*.partial`, and keep the history there with snapshots, because a mirror also deletes what Ark deletes. Ark never changes a finished file, so the volume can be synced while it runs. [Ark's operations guide, section 4](https://github.com/deloarts/ark/blob/main/docs/OPERATIONS.md#4-the-off-site-copy-on-a-nas) has a ready sync container and the settings for Resilio Sync, Syncthing and rsync.

**The daily check there is required.** It is the one alarm that still works when the server, Ark or the sync is gone. Run it on the second machine on a schedule that notifies someone when it fails:

```bash
docker run --rm --network none \
    --volume /volume1/ark/glados:/backups:ro \
    ghcr.io/deloarts/ark:v0.1 verify --root /backups --max-age 26h
```

**A cloud bucket (optional).** Ark can also copy every backup to an S3 bucket with versioning and object lock, where even someone with the server's keys cannot destroy it before the lock expires. Set `ARK_AGE_RECIPIENT` and the `ARK_CLOUD_*` keys of `.env.example`, then press **Test** in the tab. The bucket and the rights its key needs are described in [Ark's operations guide, section 6](https://github.com/deloarts/ark/blob/main/docs/OPERATIONS.md#6-the-cloud-tier).

### 3.5 how long deleted data stays in the backups

What a user deletes in Glados stays in the backups until they expire. State this in your own privacy and retention documents:

- A nightly or manual backup is kept for the days set in the tab. The newest seven (or the number set there) stay whatever their age, so when the backups stop, the last ones are kept for longer.
- A pre-migration dump has no age limit. Ark keeps it until five newer database versions have one, which can take many months.
- The database a restore replaced stays on the server until the next restore ([4.1](#41-restoring-a-backup)).
- Copies off the server follow the retention of the NAS snapshots and the bucket's object lock.

## 4 restore

A restore runs on the server and is started through the stack's variables, so it works from Portainer as well as from a shell. There is no restore button: a restore replaces the database Glados itself runs on, so Ark's one-shot `ark-restore` service does it.

### 4.1 restoring a backup

1. **Pick the backup** in **Settings → Storage and Backup** and click **How to Restore**. The dialog shows the variables of the next step filled in.

2. **Set the variables** in the env file, in Portainer in the stack's environment variables:

   | Variable | Value |
   | -------- | ----- |
   | `ARK_RESTORE_BACKUP` | The id of the backup |
   | `ARK_RESTORE_CONFIRM` | The same id again |
   | `ARK_RESTORE_REQUEST` | The current UTC time, such as `2026-12-12T09:30Z`. It is valid for an hour, and each time runs only once |
   | `COMPOSE_PROFILES` | Add `ark-restore` to what is already there, e.g. `seaweedfs,ark-restore` |
   | `RESTORE_AGE_IDENTITY` | Only for an encrypted backup: the line of `ark-identity.txt` that starts with `AGE-SECRET-KEY-` ([3.3](#33-encryption)). Leave out the comment lines above it, since a variable holds one line only |

3. **Update the stack**, or run `docker compose up -d`. The update also restarts the backend and Postgres, because their env file changed. Glados then keeps running and fails its requests from the moment the databases are swapped, so tell the users beforehand.

4. **Follow the log** of `glados-ark-restore-1` until it reports that the restore is finished and the container exits with `0`. Ark first checks the backup and backs up the current state. A restore that stops before the swap changes nothing, and the log says why.

5. **Restart the backend**: `docker compose restart backend`, in Portainer Containers → `glados-backend-1` → Restart. Ark leaves the restored database closed until then, so the backend cannot go on with what it cached from the old data. If the backup is older than the last migration, the backend takes a pre-migration dump and migrates it.

6. **Remove the variables again**, `RESTORE_AGE_IDENTITY` above all, take `ark-restore` out of `COMPOSE_PROFILES`, and update the stack.

> [!IMPORTANT]
> A restore also rolls back the number counters, while the PDM vault and the
> printed labels keep the numbers drawn after the backup. When the PDM
> integration is enabled, run a PDM poll from **Settings → SolidWorks
> PDM** before users create items again, so the numbers PDM already holds are
> registered before the counters hand them out a second time.

> [!IMPORTANT]
> A restore also brings back the accounts as they were at the backup. An
> account deactivated since then is active again, a password reset since then
> has its old password, and old sessions, access tokens and passkeys work
> again. Repeat the deactivations, permission changes and password resets made
> since the backup, then use **Terminate All Sessions** in **Settings →
> Users**.

**The files** go back to where Glados reads them: the `media` volume, or the bucket the `STORAGE__*` keys name. Files uploaded after the backup stay. `ARK_RESTORE_FILES=missing` writes back only files that are gone, and `none` restores the database alone.

**The previous database** stays as `glados_before_restore_<time>` until the next restore, so what was written after the backup can still be looked up there, for example with pgAdmin ([5.7](#57-database-console-pgadmin)). To undo a restore, restore the backup Ark took at its start.

**When writing the files failed**, the database stays closed and the backend does not start. Fix the cause the log names, set `ARK_RESTORE_REQUEST` to the current time and update the stack again; Ark then writes only the files.

**When Ark's own state is lost** after the swap, for example because the `ark_state` volume was deleted, the backend does not start either, since Ark no longer reports that a restore waits for it. Set `ARK_RESTORE_REQUEST` to the current time and update the stack again to repeat the restore. If the log of the first restore already reported that it finished, opening the database by hand is enough; with other values of `POSTGRES_USER` and `POSTGRES_DB`, change both names:

```bash
docker compose exec postgres psql -U glados -d postgres \
  -c 'ALTER DATABASE "glados" WITH ALLOW_CONNECTIONS true'
```

Without a shell, run the `ALTER DATABASE` statement in pgAdmin ([5.7](#57-database-console-pgadmin)), connected to the database `postgres`.

> [!WARNING]
> Never point the `ark` service at a restore by changing its command. Its
> restart policy would run the restore again every time it ends.

Every variable is listed in [Ark's interface, section 8](https://github.com/deloarts/ark/blob/main/docs/interface.md#8-restore).

### 4.2 after a lost server

1. Install Glados on the new server with the same version and **the same env file** ([INSTALLATION.md](INSTALLATION.md)), above all the same `SECURITY__ENCRYPTION_KEY`, and start it once, so that Docker creates the volumes. Then stop the `ark` service, so it neither backs up nor prunes while the folder is incomplete.
2. Copy the backup folder from the second machine into `/var/lib/docker/volumes/ark-backups-glados/_data` and give it to UID 1000 (`chown -R 1000:1000`). This needs access to the server's disk. Start `ark` again.
3. Restore the newest backup as in [4.1](#41-restoring-a-backup). Add `ARK_RESTORE_SAFETY_BACKUP=skip`, since the new database holds nothing worth keeping.

The backend sends the new Ark the schedule and the retention that were in the backup. When the second machine is lost too, or nobody can reach the server's disk, `ARK_RESTORE_FROM=cloud` reads the backup from the cloud bucket instead; read [Ark's operations guide, section 7](https://github.com/deloarts/ark/blob/main/docs/OPERATIONS.md#7-restore) first.

### 4.3 undoing an update

An older image cannot run on a database a newer one has migrated, so going back needs the dump Ark took before the migration. Everything written since the update is lost from the live database.

1. Set the restore variables for the pre-migration dump of the update as in [4.1](#41-restoring-a-backup), steps 1 and 2. **In the same edit, set `GLADOS_VERSION` back to the previous release.** With the new version still set, its backend could open the restored database first and migrate it again.
2. Update the stack and follow the log of `glados-ark-restore-1` as in 4.1. Until the restore is finished, the old backend cannot use the database and restarts again and again, with an error in its log that a newer version has migrated the database. That is expected, and so is a stack update that is reported as failed because the backend is unhealthy. Afterwards it opens the restored database on its next try, which can take a minute, so it needs no restart by hand. The dump holds the database only; the files stay as they are.
3. Once the restore is finished and `glados-backend-1` is healthy, remove the restore variables and the profile, and update the stack. This also starts the frontend if the first update left it stopped.

When the previous version does not use Ark yet, such as an older staging image, it cannot open the database itself. After the restore is finished, open it by hand with the `ALTER DATABASE` command of [4.1](#41-restoring-a-backup).

When a migration failed, the database is unchanged and no restore is needed: set `GLADOS_VERSION` back and update the stack.

## 5 recovery commands

These commands cover the cases where the UI cannot help because signing in itself is broken. They run through the container entrypoint, so **access to the container is the authority**: a host shell, `docker compose run` or a container console all count, and there is no login and no permission check. They are safe to run while the live backend keeps serving. They are dispatched before `alembic upgrade head`, so they also work while the schema is mid-upgrade.

List the commands:

```bash
docker compose run --rm backend admin --help
```

**Portainer:** open Containers → `glados-backend-1` → Console → command `/bin/sh`, user `glados` → Connect, and run `python -m src.bootstrap.cli.admin <subcommand> …`. The `admin` shorthand is not available there ([6](#6-portainer-notes) explains why). This works for every subcommand: `enable-local-login`, `disable-ldap`, `reset-totp USERNAME`, `unlock-users [--user USERNAME]`, `replay-dead-letters`, `republish-outbox --since TIME`, `lifecycle-drift`, `lifecycle-repair`. If the backend is down, use the [maintenance container](#61-maintenance-container) and run `/entrypoint.sh admin <subcommand> …` there.

Background: [reference/operations-recovery.md](reference/operations-recovery.md).

### 5.1 re-enabling password sign-in

Password sign-in is the only interactive login method, so switching off *Settings → Security → allow local login* stops every ordinary user signing in with `403`. The UI warns before saving, but it can still happen by accident. There are two ways back:

1. **Sign in as the system user.** It is exempt from the setting and can switch it back on. Its password is `INIT__PASSWORD` in the env file.
2. **Run the command**, which needs no login and changes nothing if password sign-in is already on:

   ```bash
   docker compose run --rm backend admin enable-local-login
   ```

   **Portainer:** Console → `python -m src.bootstrap.cli.admin enable-local-login`.

The system account `system` is created on first start from `INIT__FULL_NAME`, `INIT__MAIL` and `INIT__PASSWORD`. Its 2FA is mandatory and its sessions expire 15 minutes after login; [5.2.1](#521-resetting-the-system-users-2fa) resets its 2FA.

Background: [reference/operations-recovery.md](reference/operations-recovery.md).

### 5.2 resetting a user's 2FA

A user who lost their authenticator cannot pass the two-factor prompt and cannot remove it under *Account → Security* either, because that asks for a current code. An administrator with `write:settings` normally clears it in **Settings → Users → (select user) → Reset 2FA**. When nobody with that permission can sign in, run:

```bash
docker compose run --rm backend admin reset-totp i000
```

**Portainer:** Console → `python -m src.bootstrap.cli.admin reset-totp i000`.

The user enrols again from *Account → Security* at their next sign-in.

> [!NOTE]
> A reset leaves the user's sessions intact. If the device may be
> compromised rather than lost, also terminate their sessions in **Settings →
> Users**. The reset does revoke every "trust this device" grant of the user.

#### 5.2.1 resetting the system user's 2FA

The UI's **Reset 2FA** button is unavailable for the system account, so this command is the only way:

```bash
docker compose run --rm backend admin reset-totp system
```

**Portainer:** Console → `python -m src.bootstrap.cli.admin reset-totp system`.

At its next login the system account shows a fresh QR code and enrols again. Its existing sessions stay, but they expire 15 minutes after login anyway.

#### 5.2.2 removing a user's passkeys

A passkey (Windows Hello, Touch ID, a security key) signs in without password and TOTP code. Users manage their own under *Account → Passkeys*. When a device is lost or stolen, an administrator with `write:settings` removes all of a user's passkeys in **Settings → Users → (select user) → Remove Passkeys**. Like the 2FA reset this leaves the sessions intact. **Terminate Session** in the same list ends the sessions, access tokens and trusted devices and removes the passkeys in one step, which is the right answer when the device may be in someone else's hands. Deactivating the account blocks passkey sign-in at once.

When someone leaves who signed in through the directory, blocking them there is not enough, above all for a shared account of the shop floor: follow [operations-recovery.md section 4.2](reference/operations-recovery.md#42-when-someone-leaves-and-signs-in-through-the-directory).

Passkeys are bound to the host name in `DOMAIN` and need `https`, see [INSTALLATION.md, section 5](INSTALLATION.md#5-configuration). The system account cannot hold passkeys.

Background: [reference/operations-recovery.md](reference/operations-recovery.md).

### 5.3 releasing login lockouts

With *Settings → Security → max login attempts* above 0, repeated failed sign-ins for one user from one address lock that address out for that user, and further attempts from there answer `429` until the lock expires after *lockout duration minutes*. From any other address the user only waits a short, growing delay of at most a minute, so nobody can shut an account out everywhere by failing on purpose. An address that fails on many usernames is locked for 15 minutes regardless of the setting. A new install ships with 5 attempts and 15 minutes; `0` disables the per-user limits.

Release locks early with:

```bash
# Everyone, address locks included:
docker compose run --rm backend admin unlock-users

# A single account, on every address:
docker compose run --rm backend admin unlock-users --user i000
```

**Portainer:** Console → `python -m src.bootstrap.cli.admin unlock-users` (everyone), or `unlock-users --user i000` for a single account.

Lockout state lives in Redis. While Redis is down, each backend worker enforces the limits from its own memory, and the log shows a warning.

Background: [reference/operations-recovery.md](reference/operations-recovery.md).

### 5.4 SMTP certificate verification

*Settings → Mail → verify certificate* makes outbound SMTP validate the relay's TLS certificate, so an invalid certificate fails the send. New installs ship with it on; turning it off is the opt-out for an internal relay on a private CA. Before turning it on for a relay of uncertain configuration, run *Settings → Mail → Test connection*, which reports pass or fail at once instead of letting the background notification digest fail silently hours later.

Background: [reference/operations-recovery.md](reference/operations-recovery.md).

### 5.5 LDAP certificate verification

*Settings → Authentication → verify certificate* makes an LDAPS or StartTLS bind validate the directory's certificate. New installs ship with it on. Run *Settings → Authentication → Test connection* before saving a change to it against a live directory, because it binds with the new settings before they are stored.

> [!WARNING]
> Enabling verification untested on an install bound against an internal CA
> risks `401` for every directory user at once. Recovery does not need the
> directory: sign in as `system`, which is exempt from directory routing, or
> run `admin disable-ldap` as in [5](#5-recovery-commands).

Background: [reference/operations-recovery.md](reference/operations-recovery.md).

### 5.6 private webhook targets

Glados never sends a webhook to the local host, a link-local or cloud metadata address, or the stack's own network and services, whatever the settings say. *Settings → Features → Allow Private Webhook Targets* decides whether a webhook may reach private ranges such as RFC 1918, where other servers of the company network live. New installs ship with it on; turn it off when every receiver is on the internet. The target is checked when a subscription is created or edited and again before every delivery, and a refused delivery shows *Refused* in the delivery log. How a receiver checks the signature is in [reference/operations-recovery.md section 8](reference/operations-recovery.md#8-webhook-targets-and-signatures).

Background: [reference/operations-recovery.md](reference/operations-recovery.md).

### 5.7 database console (pgadmin)

For one-off inspection and data fixes no admin command covers, the stack ships an opt-in pgAdmin container. It is a second login in front of the production database: start it for the task and stop it afterwards.

1. Set `PGADMIN_DEFAULT_EMAIL` and `PGADMIN_DEFAULT_PASSWORD` in the env file (see `.env.example`). They are pgAdmin's own login, not the database user.

2. Start it:

   ```bash
   docker compose --profile pgadmin up -d pgadmin
   ```

3. Reach it. It binds to `127.0.0.1:5050` on the host by default, so tunnel from your workstation:

   ```bash
   ssh -L 5050:127.0.0.1:5050 <host>
   ```

   Then open <http://localhost:5050>. `PGADMIN_PORT` changes the port. On a host without shell access, `PGADMIN_BIND=0.0.0.0` exposes it on every interface; do that only on a trusted network and stop the container as soon as you are done.

4. Register the database once (Add New Server): host `postgres`, port `5432`, maintenance database and username from `POSTGRES_DB` and `POSTGRES_USER`, password from `POSTGRES_PASSWORD`. The `glados_pgadmin` volume keeps the registration and the saved password.

5. Stop it when done:

   ```bash
   docker compose --profile pgadmin stop pgadmin
   ```

   In Portainer, removing `pgadmin` from `COMPOSE_PROFILES` does the same on the next redeploy. Nothing in the app depends on it.

> [!CAUTION]
> Prefer an admin command from [5.1](#51-re-enabling-password-sign-in) to
> [5.6](#56-private-webhook-targets) where one exists. pgAdmin bypasses every
> domain rule the application enforces, including part-number uniqueness and
> the PDM field-ownership rules in
> [FIELD_OWNERSHIP.md](FIELD_OWNERSHIP.md).

### 5.8 replaying dead-lettered events

When a consumer group (notifications, webhooks, auto_print, pdm_sync, edp_pictures, schedule) fails the same event five times in a row, the event moves to the Redis stream `glados:events:dead`, `glados_events_dead_lettered_total` goes up, and the backend log names the group, id and event type. Nothing is lost. The event design is in [ADR 0002](adr/0002-transactional-outbox-redis-streams.md).

Look at them:

```bash
docker compose exec redis redis-cli XRANGE glados:events:dead - + COUNT 20
```

Once the cause is fixed (a bug deployed, a printer back online, a webhook endpoint reachable again), put them back on the events stream, oldest first:

```bash
docker compose run --rm backend admin replay-dead-letters --limit 100
```

Every consumer group sees a replayed event again, but groups that already handled it skip it.

Background: [reference/operations-recovery.md](reference/operations-recovery.md).

### 5.9 lifecycle drift report

The status of a lot, lot position, production order, order, order line or demand is stored, and the lifecycle rules derive it from recorded facts and intents ([ADR 0008](adr/0008-derived-lifecycle-statuses.md)). `lifecycle-drift` lists every stored lifecycle field that disagrees with that derivation and changes nothing, so it is safe against the live backend.

```bash
docker compose run --rm backend admin lifecycle-drift
```

**Portainer:** Console → `python -m src.bootstrap.cli.admin lifecycle-drift`.

Save a report with `-T`, which keeps the terminal's line endings out of the file:

```bash
docker compose run --rm -T backend admin lifecycle-drift --json > lifecycle-drift-$(date +%F).json
```

`--json` prints one JSON document instead of the table, and `--only lots,orders` limits the report to some tables. The command exits `0` when no row differs and `1` when any does. Rows marked as fact anomalies are contradictions in the facts themselves, which only a person can settle.

Background: [reference/operations-lifecycle-repair.md](reference/operations-lifecycle-repair.md).

### 5.10 lifecycle repair

`lifecycle-repair` writes what `lifecycle-drift` lists: every stored status, kind, completed count and stamp that differs gets its derived value. Without `--apply` it is a dry run that only shows what it would write.

```bash
# Dry run, then the repair:
docker compose run --rm backend admin lifecycle-repair
docker compose run --rm backend admin lifecycle-repair --apply
```

**Portainer:** Console → `python -m src.bootstrap.cli.admin lifecycle-repair [--apply]`.

Every change gets a changelog line in the system user's name. The repair **publishes no events**, so no notification, mail, webhook or automatic print follows, and open pages show the repaired rows after a reload. It is safe to run against the live backend. If it stops with exit code `3`, run it again: committed pages stay written and it carries on where it stopped. Options are `--apply`, `--json`, `--only` and `--batch 200`.

Background: [reference/operations-lifecycle-repair.md](reference/operations-lifecycle-repair.md).

### 5.11 republishing events after a Redis loss

Redis holds the events stream that notifications, webhooks, automatic prints, the PDM sync, Data Portal pictures and schedule walks are driven by. The database keeps every event the relay put on the stream for 30 days, so when Redis loses its data (a restart without its volume, a flush, a restore of an older Redis), nothing is lost for good: the events it still owed are put back with `republish-outbox`.

1. Bring Redis back. The backend needs no restart: each consumer group notices that Redis lost it, logs an error naming the group and creates itself again at the end of the stream. Events relayed until then are not seen by that group.
2. Choose the last good point, a time when Redis still held its data and every group had caught up, such as shortly before the restart or flush. When unsure, go further back: consumers skip events they already handled.
3. Count, then republish. Times need a UTC offset:

```bash
docker compose run --rm backend admin republish-outbox --since 2026-11-04T06:00:00+01:00 --dry-run
docker compose run --rm backend admin republish-outbox --since 2026-11-04T06:00:00+01:00
```

**Portainer:** Console → `python -m src.bootstrap.cli.admin republish-outbox --since TIME [--until TIME] [--type EVENT_TYPE] [--dry-run]`.

`--until TIME` stops at a later point and `--type`, repeatable, limits it to some event types, such as `--type OrderCanceled`. The command appends the events behind newer ones, which is fine, since no consumer relies on the order of events. It exits `1` when Redis fails part way; run it again with the same bounds.

A republished event repeats nothing a consumer already did, with these exceptions: a notification whose every recipient has deleted it comes back, mails included, and a PDM file trigger refreshes its file once more. So the further back `--since` goes, the more deleted notifications can return.

Background: [reference/operations-recovery.md](reference/operations-recovery.md#61-republishing-outbox-events).

## 6 portainer notes

Points specific to running the stack from a Portainer stack rather than the CLI:

- **Console skips the entrypoint.** `docker/entrypoint.sh` dispatches the `admin` shorthand, and a Console session (Containers → `glados-backend-1` → Console → command `/bin/sh`, user `glados` → Connect) bypasses it. Call the module directly instead: `python -m src.bootstrap.cli.admin <subcommand> …`, which is safe next to the live app.
- **Restoring a backup.** A restore needs no console. It is started through the stack's variables ([4.1](#41-restoring-a-backup)).
- **Stack environment variables.** `ENV_FILE=stack.env` makes `docker-compose.yml` load the `stack.env` file Portainer writes from the stack's variables (the default is `.env`). `COMPOSE_PROFILES` enables profiles without a `--profile` flag, comma-joined, e.g. `COMPOSE_PROFILES=seaweedfs,pgadmin`. Verify the exact field name and behaviour on your Portainer version first.
- **Profiles for operations.** `maintenance` starts the idle `glados-maintenance-1` for the `admin` commands ([6.1](#61-maintenance-container)). `ark-restore` runs a restore ([4.1](#41-restoring-a-backup)). `pgadmin` with `PGADMIN_DEFAULT_EMAIL`/`PGADMIN_DEFAULT_PASSWORD` starts `glados-pgadmin-1`; a Portainer host usually has no SSH for the tunnel in [5.7](#57-database-console-pgadmin), so this is the case for `PGADMIN_BIND=0.0.0.0`. Remove each of them again once done.
- **Common commands.** `docker compose logs -f backend` is Containers → `glados-backend-1` → Logs, and `docker compose ps` is Stacks → glados or Containers.
- **Registry credentials.** The published images are public and need none. Images of your own in a private registry need credentials under Registries in Portainer, not in the stack file.

### 6.1 maintenance container

The `maintenance` service is an idle container with the backend's image, environment and volumes that runs neither migrations nor the app. It is on the internal network only and does not know Ark, so never run `alembic upgrade` in it: the dump before the migration would be missing. Use it for the `admin` commands ([5](#5-recovery-commands)) while the backend does not start:

1. Add `maintenance` to the stack's `COMPOSE_PROFILES`, comma-joined with anything already there, and **Update the stack**, so `glados-maintenance-1` is created.
2. Containers → `glados-maintenance-1` → Console → command `/bin/sh`, user `glados` → Connect, and run `/entrypoint.sh admin <subcommand> …`. Calling the entrypoint script by its path runs the dispatch a Console session otherwise skips.
3. Remove `maintenance` from `COMPOSE_PROFILES` and **Update the stack** again.

## 7 monitoring & logs

### 7.1 logs

The application writes every log line to **stdout**: `docker compose logs -f backend`, or Portainer → Containers → `glados-backend-1` → Logs. Two independent thresholds (`DEBUG`, `INFO`, `WARNING`, `ERROR`) decide where a line goes:

| Variable       | Destination                                      | Default                                       |
| -------------- | ------------------------------------------------ | --------------------------------------------- |
| `LOG_LEVEL`    | stdout                                           | `DEBUG` (the shipped `.env.example` sets `INFO`) |
| `LOG_DB_LEVEL` | `log_table`, shown in the in-app **Logs** tab    | `INFO`                                        |

Set either one to `DEBUG` to troubleshoot without touching the other, then restart the backend. Request audit rows (writes, PAT and API-key calls) are stored regardless of both settings. A database outage never slows requests down because of logging; lines that cannot be stored are dropped and counted.

**Retention.** Old rows are deleted hourly according to **Settings → Retention**: `log_table` after the log retention period, and the PAT and API-key usage logs and the settings audit after the audit retention period (`0` keeps them forever). Lot history and the security log are never purged.

**Security log.** Logins and refused logins, login throttling, logouts and ended sessions, account, permission and group changes, tokens and keys created and revoked, and password, 2FA and passkey changes are recorded in **Settings → Security Log**, which every holder of `read:settings` can read. Unlike the app log it survives the retention and log rotation. What it records and how its size stays bounded: [reference/operations-monitoring.md section 1.5](reference/operations-monitoring.md#15-the-security-log).

**Format.** `LOG_FORMAT=text` (the default) writes human-readable lines such as `2026-07-13 02:00:00,123 | INFO | rid=a1b2c3d4 | user=i000(id=7) | glados
| HTTP GET /api/v1/web/orders → 200 [12.3ms]`. `LOG_FORMAT=json` writes one
JSON object per line for a log aggregator such as Loki or Elastic.

**Correlation.** Every request carries an `X-Request-ID`, taken from the caller's header or minted, echoed in the response and attached to every log line of the request (`rid`). Use it to pull one request's lines out of an aggregator or to match a client-reported error.

**Rotation.** `docker-compose.yml` caps each container's log at five files of 20 MB, which matters on a default Docker install where `json-file` logs grow without limit.

Background: [reference/operations-monitoring.md](reference/operations-monitoring.md).

### 7.2 endpoints

| Endpoint   | Purpose                                                                                       | Reachable from |
| ---------- | --------------------------------------------------------------------------------------------- | -------------- |
| `/health`  | Liveness: always `{"status": "ok", "version": ...}`. Docker's `HEALTHCHECK` watches it.       | Public, through the frontend's nginx |
| `/ready`   | Readiness: `200` when the database and Redis answer, `503` otherwise. Meant for an external prober or alert. Its `warnings` list names each backup problem ([3](#3-backup)) and each background task that stopped in a worker, without changing the status. | Public, through the frontend's nginx |
| `/metrics` | Prometheus exposition text ([7.3](#73-metrics)).                                              | **Docker network only**, at `http://backend:3000/metrics` |

None of them needs authentication. `/metrics` is deliberately not proxied. To scrape it from a Prometheus outside this compose project, use one of:

- **Join the network.** The Docker network is named after the compose project, so `internal` becomes `glados_internal`. Attach an existing Prometheus with `docker network connect glados_internal <prometheus-container>`, or add Prometheus as a service in an override file with `networks: [internal]`, and scrape `backend:3000/metrics`.
- **Static target.** If Prometheus runs on the same host outside the project, publish the backend port to loopback in a `docker-compose.override.yml` (`ports: ["127.0.0.1:<port>:3000"]` on the `backend` service, the same loopback binding [INSTALLATION.md, section 6.2](INSTALLATION.md#62-bind-the-container-port-to-localhost) describes for the frontend) and scrape `127.0.0.1:<port>`.

Background: [reference/operations-monitoring.md](reference/operations-monitoring.md).

### 7.3 metrics

`GET /metrics` combines the standard HTTP request metrics (`http_requests_total`, `http_request_duration_seconds` and others) with `glados_*` gauges and counters computed on every scrape: database pool use, slow queries, dropped log lines, outbox and event stream backlog, dead-lettered events, backup and PDM sync health, background tasks that stopped, live connections and the running version. A source that fails, such as Redis being down, is left out of that scrape rather than failing the endpoint.

**Suggested alert rules:**

| Alert                        | Condition                                                                 | Why |
| ---------------------------- | ------------------------------------------------------------------------- | --- |
| Outbox backlog stuck         | `glados_outbox_unpublished_messages > 0` for 10 minutes                    | The relay normally drains within seconds; a lasting backlog means it is stuck or the events stream is unreachable |
| Event stream pending growing | `glados_event_stream_pending_messages` rising over 15 minutes              | A consumer group is not keeping up or has stopped acking |
| Not ready                    | `/ready` not `200` for 2 minutes                                          | The database or Redis has been unreachable long enough to matter |
| Backup overdue               | `time() - glados_backup_last_success_timestamp_seconds > 36 * 3600`        | No successful backup in 36 hours, although one runs every night ([3](#3-backup)) |
| Dead-lettered events         | `increase(glados_events_dead_lettered_total[1h]) > 0`                      | An event failed five deliveries; fix the cause, then replay it ([5.8](#58-replaying-dead-lettered-events)) |
| Background task stopped      | `glados_background_task_up == 0`                                           | An event consumer, scheduler or the outbox relay ended in a worker and nothing restarts it; read the CRITICAL log line, then restart the backend ([reference](reference/operations-monitoring.md#33-background-tasks)) |
| Elevated 5xx rate            | `rate(http_requests_total{status=~"5.."}[5m])` above the deployment's baseline | Standard error-rate alert; the threshold depends on normal volume |

**PDM alerting.** These rules watch the PDM integration on top of the ones above:

```yaml
groups:
  - name: pdm
    rules:
      - alert: PdmPollStale
        expr: time() - glados_pdm_last_poll_success_timestamp_seconds > 45 * 60
        for: 5m
        annotations:
          summary: No successful scheduled PDM poll in over 45 minutes (3x the poll interval).
      - alert: PdmAddInSilent
        expr: >
          time() - glados_pdm_last_trigger_timestamp_seconds > 4 * 3600
          and on() glados_pdm_last_run{counter="changed"} > 0
        for: 5m
        annotations:
          summary: No add-in change-notification sync in 4 hours despite the last run seeing changed files.
      - alert: PdmTriggerRejected
        expr: increase(http_requests_total{handler="/api/v1/key/pdm/files/changed",status=~"401|403|429"}[15m]) > 0
        annotations:
          summary: The add-in's change-notification calls are being rejected by auth or rate limiting.
      - alert: PdmBacklog
        expr: glados_pdm_files{sync_state="conflict"} > 0
        for: 24h
        annotations:
          summary: Parked PDM file conflicts have sat unresolved for a full day.
      - alert: PdmConsumerStuck
        expr: glados_event_stream_pending_messages{group="pdm_sync"} > 0
        for: 10m
        annotations:
          summary: The pdm_sync consumer group has unacked messages and is not keeping up.
```

Background: [reference/operations-monitoring.md](reference/operations-monitoring.md), which lists every metric.

### 7.4 prometheus multiprocess mode

The backend's worker processes share their metrics through the directory in `PROMETHEUS_MULTIPROC_DIR`, which `docker-compose.yml` sets and the entrypoint creates and empties on every start. Nothing needs configuring; a scrape always sums the live workers only.

Background: [reference/operations-monitoring.md](reference/operations-monitoring.md).

### 7.5 worker processes and restarts

`GUNICORN_WORKERS` (default 4) sets how many worker processes the backend container runs. Each worker has its own database pool, so the connection budget in [7.6](#76-database-connections-and-timeouts) scales with it.

On a restart (redeploy, `docker compose restart`) the live-update streams close at once and browsers reconnect by themselves. Other requests get up to 25 seconds to finish, inside gunicorn's 30 seconds and the container's 35-second `stop_grace_period`, so Docker never kills a worker mid-request.

**Request rate limit.** The frontend container's nginx allows each client 50 API requests per second with a burst of 200 and answers `429` beyond that. Normal use never reaches it. The client is the address nginx resolves from its trusted proxies ([INSTALLATION.md, section 6.7](INSTALLATION.md#67-client-addresses-behind-proxies)), so a client cannot pick another bucket; behind a proxy that is not trusted, every client shares that proxy's bucket.

### 7.6 database connections and timeouts

Each worker keeps its own pool of `DATABASE__POOL_SIZE` (default 5) connections plus up to `DATABASE__MAX_OVERFLOW` (default 5) under load. A request that finds the pool exhausted waits `DATABASE__POOL_TIMEOUT_SECONDS` (default 10) and then fails with a 503 `DatabaseBusyError`. With 4 workers that is at most 40 connections against Postgres' `max_connections=100` (set in `docker-compose.yml`), which leaves room for backups, migrations, the maintenance container and pgAdmin. When raising workers or pool sizes, keep `workers x (POOL_SIZE + MAX_OVERFLOW)` well below `max_connections`.

Every backend connection carries three server-side limits, set in seconds through these variables (`0` disables):

| Limit | Env var | Default | Effect when hit |
|---|---|---|---|
| `statement_timeout` | `DATABASE__STATEMENT_TIMEOUT_SECONDS` | 30 | The statement is cancelled and the request gets a 503 `DatabaseTimeoutError`. |
| `lock_timeout` | `DATABASE__LOCK_TIMEOUT_SECONDS` | 5 | The row-lock wait is cancelled and the request gets a 503 `DatabaseLockTimeoutError`. |
| `idle_in_transaction_session_timeout` | `DATABASE__IDLE_IN_TRANSACTION_TIMEOUT_SECONDS` | 60 | Postgres closes a connection left idle inside an open transaction. |

Statements slower than 500 ms are logged by Postgres in its own container log and by the backend with the request id and user that issued them (`glados_db_slow_queries_total`). Backend connections show up in `pg_stat_activity` as `glados-<host>-<pid>`, one name per worker:

```sql
SELECT application_name, state, count(*)
FROM pg_stat_activity
WHERE application_name LIKE 'glados-%'
GROUP BY 1, 2 ORDER BY 1, 2;
```

Background: [reference/operations-monitoring.md](reference/operations-monitoring.md).

## 8 PDM synchronisation

Glados keeps the catalogue in sync with a SOLIDWORKS PDM vault in two ways that end in the same ingest: a background poller that runs on one worker at a time, and a change notification the PDM vault add-in sends with each signed-in user's personal access token, which a `pdm_sync` consumer group processes. Every poll and every single-file refresh writes a row to the PDM sync run log, which keeps the runs of the last 30 days; every run drops the older ones when it ends. The PDM alerts are in [7.3](#73-metrics).

See [PDM_INTEGRATION.md](PDM_INTEGRATION.md) for the full mechanism: the settings, the folder walk, the trigger contract, the ingest rules, ownership enforcement and the admin surfaces that show what happened.
