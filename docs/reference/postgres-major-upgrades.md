# postgres major upgrades

The rules for a release that moves the bundled Postgres to a new major version. No such release has shipped yet; these rules describe how the next one is built. [RELEASING.md section 8](../RELEASING.md#8-postgres-major-upgrades) explains the idea and [ADR 0014](../adr/0014-postgres-major-upgrade-by-copy-on-stack-update.md) why it is done this way. In the rules below, `OLD` and `NEW` stand for the two majors.

- [postgres major upgrades](#postgres-major-upgrades)
  - [1 when the copy is needed](#1-when-the-copy-is-needed)
  - [2 the backend image](#2-the-backend-image)
  - [3 compose in the upgrade release](#3-compose-in-the-upgrade-release)
  - [4 the copy command](#4-the-copy-command)
  - [5 the backend guard](#5-the-backend-guard)
  - [6 operator steps and rollback](#6-operator-steps-and-rollback)
  - [7 removing the old server](#7-removing-the-old-server)
  - [8 tests and docs](#8-tests-and-docs)

## 1 when the copy is needed

- The copy is needed as soon as one installation may hold data on the old major. A switch that no installation's data has to survive, as for a release that was never installed, changes the image pins and needs none of the rest.
- Installations with an external Postgres ([INSTALLATION.md section 7](../INSTALLATION.md)) upgrade their own server and must not add the services of section 3.
- An upgrade release is versioned like any other ([RELEASING.md section 1](../RELEASING.md#1-versioning-policy)), but its release notes and CHANGELOG entry say plainly that it needs the new compose file. A re-pull alone runs the new image on the old compose file, which keeps working on the old server and never upgrades.

## 2 the backend image

- `pg_dump` refuses a server newer than itself, while a newer `pg_dump` reads every older server. The backend image ships `postgresql-client-NEW` from the PGDG apt repository in the same release that brings the new server, or earlier, so the copy dumps and loads with the new server's own tools. Ark brings its own client and supports one major at a time, so the same release pins an Ark that supports the new one; otherwise the nightly backup and the pre-migration dump fail, and a failed pre-migration dump stops the backend from starting.
- Install the versioned package (`postgresql-client-NEW`), not the `postgresql-client` metapackage, and check the version at build time.

## 3 compose in the upgrade release

- `postgres` runs `NEW` on a new named volume, mounted where the new image expects its data. Since Postgres 18 the official image keeps `PGDATA` at `/var/lib/postgresql/<major>/docker` and declares `/var/lib/postgresql` as its volume.
- `postgres-legacy` runs `OLD` with the image digest of the previous release, unchanged, on the old volume at the old path, on the internal network only, without a published port, with the same env file, healthcheck, restart policy and logging. On a fresh install it initialises an empty cluster, and the copy has nothing to do.
- Never start `postgres-legacy` with `default_transaction_read_only=on`: the image's init passes the command's arguments to its temporary server, and `CREATE DATABASE` fails in a read-only transaction, which breaks fresh installs. Nothing but the copy command connects to it.
- `postgres-upgrade` is a one-shot service (`restart: "no"`) on the backend image that runs the copy command. It depends on both servers being healthy. It gets the legacy host as a plain host name (`DATABASE__LEGACY_HOST`) and derives the rest of the connection from `DATABASE__URL`; a URL built in compose from the password breaks on special characters.
- `backend`, `maintenance` and `pgadmin` depend on `postgres-upgrade` with `condition: service_completed_successfully`.
- `postgres` gets a `stop_grace_period` of about 60 seconds, so the old server is not killed mid-checkpoint while the stack switches over. The old server's lock file does not protect its data directory across containers, so safety relies on Compose stopping the old `postgres` container before `postgres-legacy` starts on the same volume; the smoke test proves it.

## 4 the copy command

The command runs in the entrypoint's allowlisted dispatch like `admin`. Its decisions rest on a marker table that a successful copy writes into the new database, holding the old cluster's system identifier, the copied revision, a fingerprint of the source (the table list and per-table row counts) and the time. `alembic_version` alone proves nothing, because anything that migrated the empty new database first would otherwise make the copy skip for good.

1. No legacy host configured: exit `0`.
2. Connect to both servers. A connection or authentication error exits `1` with a message naming the server, and never counts as an empty database. The new cluster is initialised from `POSTGRES_PASSWORD` while the old one keeps the role's current password, so a password changed only with `ALTER ROLE` shows up here.
3. Marker present and its fingerprint matches the old database: exit `0`. Every later stack update takes this path.
4. Marker present but the old database changed since, because the stack was rolled back and used: exit `1` and ask for `GLADOS_POSTGRES_UPGRADE=recopy`, which copies again and keeps the current new database aside under another name, or `GLADOS_POSTGRES_UPGRADE=keep`, which keeps the new database and ignores the change.
5. The old database has no `alembic_version`: a fresh install, exit `0`.
6. The new database has tables but no marker while the old one holds data: exit `1`. Never skip silently.
7. Otherwise copy. Drop a leftover side database of a fixed name, so a crash never leaves a second full copy behind. Create it from `template0` with the old database's encoding, collation, ctype and locale provider. Stream `pg_dump --no-owner --no-acl` from the old server into `psql -X -v ON_ERROR_STOP=1 --single-transaction`; a failed `pg_dump` kills psql before its input closes, so nothing partial commits. Check that `alembic_version` and the table list match and compare per-table row counts, each side counted in one repeatable-read snapshot. Write the marker. Swap like the restore does: rename the empty target aside, refusing when it has a table, rename the copy in, drop the empty one.
8. On start, finish a half swap: no target database, but a side database that carries the marker.
9. Any failure leaves the target as it was, prints `Postgres upgrade FAILED.` with the reason and exits `1`. The next stack update tries again.

## 5 the backend guard

- Compose enforces `depends_on` only on `up`. Starting the backend by hand after a failed copy, `up --no-deps`, `compose run`, a duplicated container or a host reboot all bypass it.
- So the backend entrypoint, before the pre-migration dump and `alembic upgrade head`, refuses to start while a legacy host is configured, the old database holds data and the marker is missing.

## 6 operator steps and rollback

- Before updating, `POSTGRES_*` must match `DATABASE__URL`, and the disk needs room for one more copy of the database with its indexes plus up to `max_wal_size` (1 GB by default) of WAL.
- The upgrade is one step: replace the stack's compose file with the release's (or move the git reference), set the version and update the stack. The operator watches `postgres-upgrade`'s log until it exits `0`; the backend then starts by itself.
- Rollback puts the previous compose file back. It runs on the old volume, so everything written on the new major since is lost. Backups taken on the new major are not guaranteed to load into the old one; rollback data comes from the old volume.
- Trying the upgrade again after a rollback stops at step 4 of the copy command and needs `GLADOS_POSTGRES_UPGRADE`.

## 7 removing the old server

- `postgres-legacy` and `postgres-upgrade` leave compose in a later release, once every known installation has upgraded (its copy exited `0` and the marker exists) and a backup taken on the new major has been restored successfully on each.
- That release adds a one-shot check on the new Postgres image that runs as root, mounts the old and the new volume read only, and fails with a message to deploy the upgrade release first when the old volume holds a cluster and the new one does not. `postgres` and `backend` depend on it. The old volume entry stays declared for this check.
- The operator deletes the old volume when satisfied; until then the previous release still rolls back.

## 8 tests and docs

- Postgres tests run the copy between an `OLD` and a `NEW` server: a full copy, every exit of section 4, `pg_dump` killed mid-stream, a rerun after a crash mid-load and after a half swap, rollback then retry with both values of `GLADOS_POSTGRES_UPGRADE`, and mismatched credentials.
- The release smoke test performs the real transition: the previous release's compose with data written, then the upgrade release's compose over it, asserting the copy and no crash recovery in the old server's log.
- CI installs `postgresql-client-NEW` on the runner, since the runner's own client is usually older than the server.
- Every pin of the old major moves: both compose files, the CI and nightly service containers, `.claude/commands/test.md`, and the docs that name the version.
