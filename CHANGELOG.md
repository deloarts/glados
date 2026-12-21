# changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Changed

- The storage connection now comes from the env file. Set `STORAGE__ENDPOINT_URL`, `STORAGE__ACCESS_KEY`, `STORAGE__SECRET_KEY`, `STORAGE__BUCKET_NAME` and `STORAGE__REGION` to the values Admin Settings → Storage shows **before** updating the stack: for the bundled SeaweedFS, `http://seaweedfs:8333`, the bucket `objects` and the values of `SEAWEEDFS_ACCESS_KEY` and `SEAWEEDFS_SECRET_KEY`. The bundled SeaweedFS now starts with `STORAGE__ACCESS_KEY` and `STORAGE__SECRET_KEY` as well, so the `SEAWEEDFS_*` keys are no longer read and can be removed. The backend refuses to start while the database names the S3 provider and the env has no connection or a different one. The Storage tab shows the connection read-only and never the secret key. `LOCAL_STORAGE__BASE_DIR` is replaced by `STORAGE__LOCAL_DIR`, which the compose file sets to the `media` volume; `STORAGE__PROVIDER` picks the provider of a new database. See [OPERATIONS.md section 2](https://github.com/deloarts/glados/blob/main/docs/OPERATIONS.md#2-storage-providers) and [ADR 0015](https://github.com/deloarts/glados/blob/main/docs/adr/0015-storage-connection-in-the-env.md).
- The provider `seaweedfs` is now called `s3`, which covers the bundled SeaweedFS and every other S3 service.
- The bundled Postgres is now version 18, on a new volume `glados_postgres18`, and the backend image ships the Postgres 18 client for backups, the pre-migration dump and the restore. An external Postgres must not be newer than 18.
- `v0.1.0` bundled Postgres 16 and has no upgrade path for its database, since it was never installed anywhere. Do not install `v0.1.0`; start on this release or later. How a future Postgres major upgrade carries existing data over is described in [ADR 0014](https://github.com/deloarts/glados/blob/main/docs/adr/0014-postgres-major-upgrade-by-copy-on-stack-update.md).

### Removed

- Azure Blob Storage is no longer a storage provider. An installation on it must move its files to `local` or `s3` with the previous version before updating.
- Switching the storage provider and the provider migration are switched off until a later version brings a background move. The old migration lost files uploaded while it copied (#49).

### Fixed

- The handbook drawer no longer fails to open a section whose anchor ends in a backslash.

### Security

- Updated Mako, virtualenv and minimatch to versions that fix their published advisories. None of them could be exploited on a Linux deployment.

## [0.1.0] - 2026-11-17

The first release of Glados, a web app that plans the work of a manufacturing shop: the catalogue of made, bought and source items, the demands of every project, purchasing, production lots, the machine schedule and quality assurance, integrated with a SolidWorks PDM vault. Backend and frontend ship together under this one version.

### Added

- Catalogue, demands and procurement: made items with revisions, bought and source items, suppliers, customers and contacts, project demands covered by allocations, supplier orders and quote requests, with every lifecycle status derived from what was recorded ([ADR 0008](https://github.com/deloarts/glados/blob/v0.1.0/docs/adr/0008-derived-lifecycle-statuses.md)).
- Production and quality: production lots, production orders on machines and machine pools, a schedule with Auto-Plan, QA tasks, nonconformities and inspection reports.
- Products, projects and engineering: products and product devices with PLC tag lists, flow sequences, calculations, checklists and meetings, kept as controlled documents with revisions and an export journal.
- Shop floor: labels and dockets on ZPL and IPP printers, terminals and infoscreens ([docs/TERMINAL_INTEGRATION.md](https://github.com/deloarts/glados/blob/v0.1.0/docs/TERMINAL_INTEGRATION.md)).
- Integrations: SolidWorks PDM ([docs/PDM_INTEGRATION.md](https://github.com/deloarts/glados/blob/v0.1.0/docs/PDM_INTEGRATION.md)), the EPLAN Data Portal, a time tracking service and a stock service over contracts Glados defines, AI agents through MCP, signed webhooks, SMTP mail and LDAP sign-in.
- Users and security: local and LDAP accounts with TOTP, passkeys and RFID sign-in, permissions through groups, personal access tokens, API keys and terminal keys, a security log and secrets encrypted at rest.
- Operations: a Docker Compose stack of prebuilt images, runtime-configured file storage, encrypted scheduled backups, a dump before pending migrations, health, readiness and metrics endpoints, and admin recovery commands ([docs/INSTALLATION.md](https://github.com/deloarts/glados/blob/v0.1.0/docs/INSTALLATION.md), [docs/OPERATIONS.md](https://github.com/deloarts/glados/blob/v0.1.0/docs/OPERATIONS.md)).
- Recommended print templates, mail templates, a PLC environment, spreadsheet column names and PDM variable maps in the `templates/` folder, imported by an admin.

### Requirements

- A Linux host with Docker Engine 24 or newer and the Compose plugin v2.20 or newer, used from the CLI or Portainer, and a TLS certificate or a Cloudflare Tunnel in front of the stack.
- An env file from `.env.example` with `GLADOS_VERSION` pinned to `v0.1`; `scripts/create_stack_env.py` generates every password and key.

Images: `ghcr.io/deloarts/glados/backend` and `ghcr.io/deloarts/glados/frontend`, tagged `v0.1.0`, `v0.1` and `latest`.

### The `pat` contract 0.1

The `pat`, `key` and `public` routes that clients outside the browser use are frozen in `backend/openapi/pat-v0.1.json`. Every 0.1.x release serves exactly this contract, and any change to it comes with a new minor ([docs/RELEASING.md, section 1](https://github.com/deloarts/glados/blob/v0.1.0/docs/RELEASING.md#1-versioning-policy)).

| Client | Version | Talks to Glados through |
| --- | --- | --- |
| [glados-sw-addin](https://github.com/deloarts/glados-sw-addin), the SolidWorks add-in | 0.1.x | the `pat` contract 0.1 |
| [glados-pdm-addin](https://github.com/deloarts/glados-pdm-addin), the PDM vault add-in | 0.1.x | the `pat` contract 0.1 |
| [glados-terminal](https://github.com/deloarts/glados-terminal), the wall display bridge and kiosk | 0.1.x | the `/infoscreen` page |
