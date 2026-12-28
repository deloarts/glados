# 0016 backups run in Ark, the shared backup sidecar

- Status: accepted
- Date: 2026-12-28

## context

Glados backed itself up from a job in the backend. It copied every stored file in full on every run and kept seven copies, so the backup storage grew with all files times the retention, and each file was loaded into memory. Archives went into the same storage provider the files were in. A restore needed a command inside a container, which is awkward on servers that are only operated through Portainer, and nothing proved that an archive could be restored. The DELOARTS web apps share a backup service, Ark, which stores each file once, dumps the database, tests a restore every week, encrypts, copies to a cloud bucket and restores in a one-shot container started by stack variables. Cuisine already runs on it in production.

## decision

The built-in backup, its restore command, its schedule and its encryption go, and Ark runs next to the backend as the `ark` service. The backend tells Ark where the files are, sends a new Ark its settings, reads its state once an hour, mails its errors and shows it in the Storage and Backup tab. The entrypoint asks Ark for a dump before it migrates a database that holds data, and refuses to migrate without one. A copy of Ark's settings stays in the database, so a server rebuilt from a backup gets them back. Improving the built-in backup instead was rejected, because each app would then maintain its own copy of the hardest code to test. No upgrade path is provided for old archives, since no installation holds data yet. The startup check that compared the env with the connection saved in the database ([ADR 0015](0015-storage-connection-in-the-env.md)) goes as well, together with the saved columns.

## consequences

Backups grow with new files only, a restore works without a shell, and the apps are backed up and restored the same way. Three more keys are required in the env file. Glados depends on Ark in one place: a pending migration waits until Ark answers, unless an operator skips the dump. Ark supports one Postgres major at a time, so an external database must be Postgres 18, and a future major upgrade needs a matching Ark. Backups are plain unless `ARK_AGE_RECIPIENT` is set, where the old backup refused to run without a key. They lie on the server's own disk until the operator sets up a copy elsewhere, which Ark's contract requires together with a daily check of that copy. The operator steps are in [OPERATIONS.md sections 3 and 4](../OPERATIONS.md#3-backup), and the rules in [operations-storage-and-backup.md section 3](../reference/operations-storage-and-backup.md#3-backups-through-ark).
