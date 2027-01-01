# changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added

- Backups now run in [Ark](https://github.com/deloarts/ark), a backup service that starts with the stack. Every night it backs up the database and the uploaded files, storing each file only once, and every week it proves with a test restore that the backup works. A restore is started through the stack's variables, without a shell. **Add `ARK_TOKEN`, `ARK_SECRET_KEY` and `ARK_DB_PASSWORD` to the env file before updating**, each at least 32 random characters (`openssl rand -hex 32`); the stack does not start without them. See [OPERATIONS.md sections 3 and 4](https://github.com/deloarts/glados/blob/main/docs/OPERATIONS.md#3-backup) and [ADR 0016](https://github.com/deloarts/glados/blob/main/docs/adr/0016-backups-through-ark.md).
- The settings tab Storage and Backup shows the state of the backups, the last restore test and the kept backups. It starts a backup, a restore test or a verification, sets the schedule and the retention, and explains how to restore a backup. The alert recipients get a mail when a backup problem appears.
- The new guide [FIRST_STEPS.md](https://github.com/deloarts/glados/blob/main/docs/FIRST_STEPS.md) leads from the first sign-in to the first finished part, with a table of recommended groups.
- Webhooks can subscribe to the new event `UserCreated`. A webhook on all events receives it from now on.
- Manage Production in the lots list shows the setup, the time per piece and the unattended share of each step it assigns. Changed times are saved before the order is created.

### Changed

- **Backups are encrypted only when `ARK_AGE_RECIPIENT` is set.** The old backup refused to run without a key. The backups are on the server's own disk, so copy the `ark-backups-glados` volume to another machine and check it there every day, as [OPERATIONS.md section 3.4](https://github.com/deloarts/glados/blob/main/docs/OPERATIONS.md#34-copies-off-the-server) describes.
- The backup warnings of `/ready` have new names: `backup:disabled` without Ark, and `backup:<code>` for each problem Ark reports, in place of `disabled`, `stored_on_host` and `encryption_key_missing`. The metrics `glados_backup_last_success_timestamp_seconds` and `glados_backup_last_failure_timestamp_seconds` keep their names and are updated once an hour.
- The storage connection now comes from the env file. Set `STORAGE__ENDPOINT_URL`, `STORAGE__ACCESS_KEY`, `STORAGE__SECRET_KEY`, `STORAGE__BUCKET_NAME` and `STORAGE__REGION` to the values Settings → Storage shows **before** updating the stack: for the bundled SeaweedFS, `http://seaweedfs:8333`, the bucket `objects` and the values of `SEAWEEDFS_ACCESS_KEY` and `SEAWEEDFS_SECRET_KEY`. The bundled SeaweedFS now starts with `STORAGE__ACCESS_KEY` and `STORAGE__SECRET_KEY` as well, so the `SEAWEEDFS_*` keys are no longer read and can be removed. The backend refuses to start while the database names the S3 provider and the env has no connection. The Storage and Backup tab shows the connection read-only and never the secret key. `LOCAL_STORAGE__BASE_DIR` is replaced by `STORAGE__LOCAL_DIR`, which the compose file sets to the `media` volume; `STORAGE__PROVIDER` picks the provider of a new database. See [OPERATIONS.md section 2](https://github.com/deloarts/glados/blob/main/docs/OPERATIONS.md#2-storage-providers) and [ADR 0015](https://github.com/deloarts/glados/blob/main/docs/adr/0015-storage-connection-in-the-env.md).
- The provider `seaweedfs` is now called `s3`, which covers the bundled SeaweedFS and every other S3 service.
- The bundled Postgres is now version 18, on a new volume `glados_postgres18`. An external Postgres must be version 18 as well, and its user must be allowed to create roles and databases, because Ark needs both.
- `v0.1.0` bundled Postgres 16 and has no upgrade path for its database, since it was never installed anywhere. Do not install `v0.1.0`; start on this release or later. How a future Postgres major upgrade carries existing data over is described in [ADR 0014](https://github.com/deloarts/glados/blob/main/docs/adr/0014-postgres-major-upgrade-by-copy-on-stack-update.md).
- The spreadsheet import reads German and English numbers and dates by fixed rules. Where a cell has two readings, such as `1.234` or `03/04/2026`, the review says how it was read and offers the other one, and a cell that is no number or date blocks its row instead of being dropped. The review of a demand import shows the wanted date. Unfinished import drafts of an older version are discarded.
- Glados refuses data over 2 MB that is not a file upload, and an error message no longer repeats everything that was sent.
- The JIT compiler of Postgres is switched off, because it slowed the search sharply once the order list grew. Glados asks for that itself, also on an external Postgres.
- The settings warn when Glados knows of no second copy of the backups.
- Deactivating a person removes them from every shared account. Before, a shared account with a deactivated member could not save anything any more, not even its theme. Reactivating does not put the person back.
- The dialog for the own password offers to remove the passkeys as well, and the dialogs that sign users out say what ends.
- Scrapping pieces at an inspection and reversing an inspection result need Record QA Inspections, on top of the permission they needed before.
- The inspection method of a step cannot change once results are booked, and the last measurement report of a booked inspection cannot be deleted.
- Rework lots take over the priority and the due date of the lot they come from, as replacement lots do, so they can be late from the first day.
- Deleting a measurement report appears in the history of its lot. Deleting an order file or a delivery picture is written to the change log of the order, and deleting an offer document to that of the quote request.
- A time estimate is at most one year. Label previews draw at most 5000 dots per side, and a docket page is at most 420 mm wide and high.
- The consent for AI agents now says that notes and other free text are sent as written, so everyone who uses an agent consents again.
- A step for a supplier that is not ordered yet is planned from today on, never in the past, and keeps its dates when the steps before it are done. The same holds for a first step whose material came from stock. Its planned pickup moves by a day each day until it is ordered.
- An archived machine no longer counts for its pools: they get no work through it, and it no longer limits what they can do. An archived pool takes no new work and keeps what it has.
- A deactivated person no longer counts towards the capacity of their crews.
- Unattended hours no longer open a day the machine's calendar closes.
- With a measuring machine as target, Manage Production in the lots list offers the open inspection steps.
- The production orders list tells two kinds of late apart. Delivery Late marks every open order of a lot that will miss its target date, Committed Day Late a committed order that will not start on the day the floor was told. Each has its own filter, which together replace the old Late filter, and Late First sorts by the target date. The marks also show on the queue cards and the planning board. Starting an order or committing it again clears the committed mark.
- A lot that is canceled, completed early or scrapped to nothing cancels its raw material demand when nothing of it arrived, also when it was already ordered. Purchasing is still told which order lines became free, and the notice says what to do with them.
- The dialog for canceling a made item demand shows what the cancel does: an ordered supplier line stays open for purchasing, and raw material that arrived is kept.
- A quote request that changed after the dialog was opened is neither awarded nor saved from it, its note included, because the prices shown may be old. The dialog says so.
- A second award to the same supplier no longer proposes the costs of the whole offer again, and the total of an offer leaves out the costs of dropped lines.
- The order page shows the change log of the order.
- The bill of materials of a project shows one row per item and unit.
- Assigning a step to an order on the lot page starts with pieces as the unit, like everywhere else.
- The IPP URI Path of a document printer is now where print jobs are sent. Before, every job went to "/". Check the path of each document printer with Test Print.
- Availability counts only the downtime inside the working time of the machine. OEE's performance and the estimate accuracy count the work inside working time and leave out orders without an estimate. The figures rise where machines stood or orders ran over nights and weekends.
- A flow sequence with very many branches shows its worst case as "at least".
- The PLC tag export fills the data type from the address, and two tags on one address are marked.
- The meeting form cannot be saved when someone else changed the meeting after it was opened. The form says so.
- A project or product is edited by its designated user also without Write Projects, as the server always allowed. The tooltip of the disabled button names the rule.
- A shorter retention of meetings asks first, because it deletes older meetings for good within the hour.
- A browser tab that was open during an update reloads itself at the next page change.
- The disk space warning also measures the folder of the uploaded files when they are stored locally, and names the fuller folder. A template of your own shows the folder once it uses the variable `path`.
- To-dos about open demands go to those who can settle them: bought items and raw material to people with Write Orders, made items to people with Write Production Lots. People with only Write Demand Items no longer get these to-dos.
- The notifications page opens the meeting or project of an entry, as the bell does.
- Webhooks subscribed to the status changes of bought and made items also receive those that PDM makes.
- Wall displays show a booking or a new date within about ten seconds. A saved screen, another screen and a message to terminals still show at once.
- The morning digest is built once a day instead of every five minutes. A planner who is given the planning permission later that day gets the next day's digest.
- The notification page and the bell load your newest 200 notifications.
- The KPIs take a period of at most two years and load less for it.

### Removed

- The built-in backup, with its Backups tab, the `restore` and `admin pre-migration-dump` commands and the keys `SECURITY__BACKUP_ENCRYPTION_KEY`, `BACKUP__PRE_MIGRATION_DUMP_DIR` and `BACKUP__PRE_MIGRATION_DUMP_KEEP`. Ark cannot read old archives, and the update deletes the record of past backup runs, not the archives themselves.
- Azure Blob Storage is no longer a storage provider. An installation on it must move its files to `local` or `s3` with the previous version before updating.
- Switching the storage provider and the provider migration are switched off until a later version brings a background move. The old migration lost files uploaded while it copied (#49).

### Fixed

- The login page says when the server did not confirm a sign-out, because a reload would then sign the user back in.
- Changing only one part of the look, or sending an empty field in a user update, no longer fails or resets the rest.
- One machine that runs around the clock and whose crew has nobody on shift no longer stops the dates of the whole shop. Its orders show "No crew hours", every other order is dated. An order on such a machine now gives up after 60 working days without anyone on shift, as on every other machine.
- A request the login page sent before the sign-in and the server answered late no longer signs the user out again. It happened on slow connections and right after a server start.
- A stored file that is missing in the storage, for example because the files were not restored with the database, is answered as "not found" (404) instead of a server error (500). The log names the file.
- A settings tab opens only once its values are loaded. Saving earlier, or after the loading had failed, overwrote them with defaults.
- Creating a user no longer waits for the mail server, and no welcome mail is sent while mail is switched off.
- The lots page works for the next person who signs in in the same tab.
- A wanted date in a restored import draft no longer moves one day back.
- An empty GTIN or VAT ID counts as none. A second item or company without one was refused before, also when it came from PDM.
- A PDM card with the GTIN of another item is shown as a conflict instead of failing the import, and checking in an unchanged card no longer adds an entry to the change log of the bought item.
- A supplier with an unknown capability or article group is refused instead of being saved without it, and restoring a supplier whose Data Portal code is in use names the reason.
- Changes to customers are recorded in their change log.
- Labels printed per completed quantity count the good pieces of that one booking. The second booking of an order printed labels for all pieces so far. The webhook event `ProductionOrderCompletionRecorded` carries the number as `quantity_accepted`.
- Manage Production in the lots list counts only what it assigned, keeps the steps it could not assign and says why at each of them.
- The material source of a lot can be switched after part of the old material arrived. Glados promised this, but refused it as a conflict.
- The first step of a lot counts all of its material: what arrived before a switch of the source, material ordered in metres or kilograms by the share that arrived, and all of it when the demand was marked fulfilled by hand. Pieces were refused in each of these cases although the material was there.
- When a supplier makes part of the first step, both shares can be booked in full and in any order. The supplier's pieces used up our material before.
- Pieces recorded as sent to the supplier with Record Provision can be received again. Glados counted them as processed already and refused the receipt once all of them were sent.
- When a supplier drops out of the first step after our share of the material arrived, the missing rest is demanded. Turning off the setting that an external first step needs no material does the same.
- Number fields follow the language of Glados. They followed the browser's language before, so "2.5" became 25 for somebody with an English Glados on a German browser. The decimal key of the number pad always works, a pasted number is read in either language, and the wrong decimal sign gets a message instead of vanishing.
- A new priority or delivery date of a lot, a new date of a project, a changed step and a new supplier of an order are planned at once.
- A crew with a deactivated member can be saved again.
- The machine calendar and Auto-Plan no longer need the right to read the settings. Without it, the calendar offered made-up working hours and Auto-Plan ignored the company's response time.
- Two people who report the same machine down at the same moment no longer get a server error.
- The inspection report's history names the member who worked on a shared account, not the account.
- The handbook drawer no longer fails to open a section whose anchor ends in a backslash.
- Item pictures are processed in a fraction of the time, and meeting notes or SVG files with unusual content no longer stall the server. A picture whose background is too busy keeps it.
- The video of the login page is streamed instead of being loaded into memory for every visitor.
- A time estimate from a PDM card that is negative, endless or absurdly large is ignored. Before, it broke the plan or the check-in.
- A database password with special characters no longer stops the migrations at the start.
- Sorted lists no longer skip or repeat rows between pages.
- Selection lists show every entry, not only the first 100, and the Bill of Material, Orders and Costs tabs of a product read everything.
- A table keeps its filters, its sort and its page after a change in a dialog.
- The dashboard picks its least complete lots from all lots in work, and the infoscreen of due lots no longer drops the most overdue ones.
- The import of demands finds a short part, supplier or project number that many longer ones contain.
- The planning exceptions keep an old order line that fell short while its demand is still open.
- A document printer that answered something unreadable left no failed print job, and an automatic print stayed in "Printing".
- Printed numbers lost digits beyond six or turned into exponent form.
- On a docket, a long part number ran into the next column, and some transparent pictures printed black.
- The step diagram of a flow sequence ignored a second action on the same device.
- Opening and saving a raw document printer switched it to IPP on port 631.
- A meeting todo being edited lost its text on a refresh, and a new todo lost it when saving failed.
- The costs of a project or product counted canceled order lines and the extra costs of canceled orders.
- Many tables and dialogs rounded quantities to one decimal, so 0.125 kg read as 0.1.
- An order line took a negative price.
- Two planners saving the steps of one lot overwrote each other. The later save is now refused when somebody else changed the steps.
- The list of waiting terminals showed the pairing code that only the display should tell.
- An address that does not exist showed an empty page. It now says so.
- `DEBUG=true` switched the start-up checks off without a word. The backend now logs a warning.
- A meeting card somebody marked as internal became public again when another person, who was writing in it, saved.
- A rework demand could not be saved any more once the part it reworks was archived.
- The unsaved text of a meeting card was offered to the next person who signed in on the same browser.
- Unsaved step changes of a lot were lost on every live refresh. They now stay, unless somebody else changed the same steps, which is then said.
- A material provision, an allocation or a fulfilment from stock that was booked was reported as failed when only the reload after it failed, which invited a second booking.
- An answer ticked while a checklist was being saved was lost, and so was a step added while a flow sequence was being saved.
- Uploading a logo or avatar discarded what was typed beside it.
- The page of an order, quote request, project or lot kept the old record after a scan or a link to another one.
- Clear in the date range broke the capacity page.
- An unknown code flooded the scanner with messages, and the camera could stay on after closing it.
- The machine page and picture cells could show the part of the order before.
- The machine planning dialog could show and save the values of the machine opened before.
- A failed load of the planning exceptions, the material receipts or the position balance looked like an empty list.
- A minimum quantity without a price was dropped from an offer.
- A picture that failed to upload for a new device went unnoticed, and one for a new user blocked the dialog.
- File lists and pictures stayed in the browser tab after signing out.
- Open pages and infoscreens stayed on old data after a restart of Redis. They read everything again now.
- Infoscreens with the weather hung for seconds while the weather service did not answer. A failure is remembered for a minute.
- Removing a logo, favicon, login video or avatar could leave a reference to a deleted file when saving failed.
- Archiving or restoring a record could write over an edit saved at the same moment.
- A project or product number with an umlaut was refused in the browser although the pattern allows it.
- The settings log can be filtered by every area. Seven were missing.
- A tab whose file could not be loaded kept spinning. It says so now and offers Reload.
- A PDM release, status change or renumbering could undo an edit of the same item saved at the same moment, such as a note.
- The change log of an item named its old status in a technical form when PDM changed it.
- Open pages started the same read several times while changes kept coming, which slowed everyone down with several planners at work.
- A save of many rows made every open list reload once per row.
- An account open on more than about 20 pages at once made those pages reload every second. The pages beyond that are now up to 45 seconds behind.
- The dashboard and the to-do page load faster with many lots.
- A slow mail server no longer makes Glados send the same notification mail every five minutes, and no longer cuts the morning digest mail off after the first planner.
- A slow background task no longer makes Glados do the tasks behind it twice.
- A catalogue with many files waiting in PDM opens without one read per file.
- A PDM synchronisation never uses more database connections than a server process has. At most four files are read in at once, unless `DATABASE__POOL_SIZE` is raised. A setting above four could stop large synchronisations.
- Searching the EPLAN Data Portal and loading its pictures no longer holds a database connection while the portal answers.
- `glados_event_stream_pending_messages` reports the groups `schedule` and `edp_pictures` too.
- Creating an order line from Manage Allocations could leave the line on the order without its share, and a second try added it again.
- When one row of Assign to Order or Manage Lots failed, the rows saved before it stayed in the panel and failed on the retry. Now only the failed row and those after it stay, and the message names it.
- Rework and scrap in one booking are split over the demands in whole pieces.
- A demand whose share of a lot was scrapped to zero no longer keeps the lot alive or gives it its date.
- Allocation buttons in the dialogs of made and source item demands are disabled without Write Allocations and say so.
- When PDM changes a part number and later changes it back, the item takes its old number again. Before, the file was stuck in a conflict and nothing of it was imported any more.
- A check-in with a blank revision date or note no longer erases the date and the comment taken from the release in PDM.
- A file that is deleted or moved away in PDM while somebody works on it marks its item as missing.
- Revisions whose names do not sort, such as 00 and then A, no longer end in a conflict at the next check-in.
- A delivery that was booked no longer shows an error when only the reload of the order fails. Clicking again booked it twice.
- A delivery of which every piece is rejected can be booked on its line.
- Archiving a device beside an edit no longer undoes the edit.
- A part without an order code or a name in the EPLAN Data Portal no longer stops the import of the whole file. Its row says what is missing.
- A file that was moved or renamed in PDM shows its new place after the next poll, and a later deletion is noticed.
- With a machine that runs around the clock, dating a long queue took longer than the time budget, and the whole shop kept its old dates. It now takes as long as for any other machine.

### Security

- Two accounts can no longer have a username or e-mail address that differs only in upper and lower case, or a username that is another account's address. Sign-in ignores case, so one of them could take over the login of the other. **The update renames accounts that differ only in case:** the oldest one, or the system account, keeps its name, the others get the suffix `dup` and their id, and the backend log names them.
- Only an administrator can rename a shared account, and while LDAP is on only an administrator can rename anyone. A new name typed at one terminal used to lock the shared account out everywhere.
- An administrator who deactivates an account, resets its password or takes a permission away while that person signs in now always wins. The sign-in wrote the whole account back as it had read it and could undo the change.
- Deactivating an account ends its sessions, access tokens and trusted devices, and reactivating it ends whatever an older version left behind. Before, an old session worked again after a reactivation. A reactivated person creates new access tokens, also for the SolidWorks add-in.
- Terminate Session, Terminate All Sessions and an administrator's password reset also remove the passkeys. An administrator who clicks Terminate All Sessions keeps their own. A passkey signed a lost device straight back in.
- The minimum password length set in the security settings is enforced. Before, the env file's value applied.
- An unknown username takes as long to refuse as a wrong password, two-factor codes sent at the same moment share one budget of tries, and a username typed to look like someone else's can no longer lock that person out.
- Updated Mako, virtualenv and minimatch to versions that fix their published advisories. None of them could be exploited on a Linux deployment.
- A stored password or key for mail, PDM, the stock service, time tracking or the EPLAN Data Portal is never sent to a changed address. Saving or testing another address asks for it again.
- Linking a contact to a project or product, and adding a new contact to a meeting or todo, need Read Contacts. A contact who attends a meeting can still get its todos.
- What a group may do is shown only to people who can see the settings.
- While names are hidden from AI agents, mail recipients, the text of notifications and the caller's name in a refusal stay hidden too.
- Someone failing to sign in as you from another place no longer slows you down where you usually sign in.

### Known limits

- Assigning many lots at once takes about a third of a second per lot, and somebody creating a lot meanwhile may have to try again.
- In small settings forms the last save wins, and a note typed while a colleague saves the same offer must be entered again.
- The reasons in the dialog for canceling a demand are English.
- A docket leaves out positions beyond 500, and one with more than about 120 needs more than 300 MB of memory while it is made.
- Regular overtime outside the working hours of a machine makes its orders look faster in the KPIs, and a night shift at the edge of the period can show too little availability.
- Pieces rejected at an inspection print no scrap tag by themselves.
- A tick made on a checklist while it is being released is not part of the release.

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
