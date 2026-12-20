# 0015 the storage connection comes from the env, the active provider from the database

- Status: accepted
- Date: 2026-12-20

## context

Glados kept its whole storage configuration in the database, the S3 endpoint, bucket and key pair included, and let an admin change it in the Storage tab without a restart. That made the files only as safe as every admin account: a taken-over session could point storage at a bucket it controlled and run the migration, which copied every stored file there. The backup sidecar Ark and its restore service also need the S3 connection, from the stack env, so a connection kept in the database would have to be decrypted and handed on. Installations run without shell access to the server, but the operator can edit the stack env in Portainer and redeploy, which is the same step as an update. The other DELOARTS apps, docman and Cuisine, already keep the connection in the env and the active provider in the database.

## decision

The connection to every provider (the local directory, and the S3 endpoint, key pair, bucket and region) is read from the `STORAGE__*` env keys only, and the Storage tab shows it read-only with the secret reduced to whether one is set. The database keeps which provider is active, `local` or `s3`, together with the backup schedule and the disk warning. `STORAGE__PROVIDER` only seeds the provider of a new database. An upgraded installation must set the env to the connection its database saved: the first start compares both and refuses to start on any difference. Keeping everything in the env, with a restart and a command line tool for moving files, was rejected because moving files needs the UI on a server without a shell.

## consequences

Pointing the files at another place needs access to the stack env, not only an admin account. A database restore cannot bring back a stale connection, since the server keeps what its env says. Moving from one S3 service to another needs both connections at once, which the single set of keys cannot hold, so it needs a second set of keys or a detour through `local`. Until a background move per object replaces it, the old migration is frozen and the provider cannot change, so a new installation picks its provider through `STORAGE__PROVIDER`. The rules are in [operations-storage-and-backup.md section 1](../reference/operations-storage-and-backup.md#1-storage-providers), and the operator steps in [OPERATIONS.md section 2](../OPERATIONS.md#2-storage-providers).
