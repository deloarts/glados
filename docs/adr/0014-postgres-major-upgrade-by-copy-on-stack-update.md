# 0014 a Postgres major upgrade copies the data into a new cluster on the stack update

- Status: accepted
- Date: 2026-12-12

## context

The stack bundles its own Postgres, and a new major version cannot open the data directory of an older one, so moving from one major to the next needs the data carried over. Some installations are operated only through Portainer, with no shell on the server and no way to place a file there, so an upgrade that asks the operator to dump and restore by hand cannot be done there at all. `pg_upgrade` needs the binaries of both majors in one container and matching data checksum settings, which differ since Postgres 18 enables checksums by default. A dump and load is slower for a very large database but rebuilds every index and works across any pair of majors.

## decision

A release that changes the Postgres major runs both servers side by side: the old one, unchanged, on its old volume, and the new one on a new volume. A one-shot service runs a backend command that streams `pg_dump` from the old server into a side database on the new one in a single transaction, checks it, writes a marker row and swaps it in by rename. Every database client waits for that service to finish, and the backend refuses to start while the old server holds data and the marker is missing. A later release removes the old server and leaves a small check that refuses to start on a volume that was never copied. The old volume is deleted by the operator, never by the stack.

## consequences

An operator upgrades by updating the stack with the new compose file, the same step in Portainer as on a shell, and rolls back by putting the previous compose file back, since the old volume is only read. The server needs disk space for a second copy during the transition, and the copy time grows with the database. An upgrade spans at least two releases, and the old server can only be removed once every known installation has upgraded and a backup taken on the new major has been restored successfully. The move from Postgres 16 to 18 did not use this, because the only release on 16, `v0.1.0`, was never installed anywhere. The rules are in [postgres-major-upgrades.md](../reference/postgres-major-upgrades.md), and the concept is in [RELEASING.md section 8](../RELEASING.md#8-postgres-major-upgrades).
