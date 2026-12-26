# Equipment Inventory example

This standalone application demonstrates WebApp-Starter's core without modifying its existing bootstrap, auth, database or configuration utilities. It is an **example**, not a production replacement for a particular office's database.

## Run the application

Download the inventory example for your platform from [WebApp-Starter releases](https://github.com/stef-k/WebApp-Starter/releases). Extract it into a program directory. Run `run.cmd` on Windows or `./run.sh` on Linux. No Python installation is needed for the compiled package. The database initializes empty; no real records are included.

For a new office installation, choose an absolute data directory. Create it, copy the packaged, fully commented `settings.example.toml` there as `settings.toml`, and edit that copy before first launch. You may instead create a minimal `settings.toml` with only the overrides you need. Do not copy over existing settings. For example, start from the extracted package directory:

```powershell
.\webapp.exe --data-dir "C:\OfficeData\Inventory"
```

```sh
./webapp --data-dir /var/lib/inventory-example
```

Use a directory writable by the intended server process (create it with appropriate permissions first). Use this same data directory during setup, all local CLI operations and unattended startup.

First start prompts for a local administrator password (at least 12 characters), hidden and repeated. The web server then starts, printing its URL and persistent data directory. Default is `http://127.0.0.1:5003/` on the host. Login is at `/login`; no credentials are initialized via the web. In named-account mode the initial username is `admin`; you can choose another before first run using the local `--set-password --username NAME` command.

### Require approval before creating inventory.sqlite

Inventory creates its database automatically by default. To require
confirmation, merge this setting into the data folder's `settings.toml`
before first launch. To cover new data folders too, set it in the
inventory application's `app/defaults.toml` before building.

```toml
[database]
# true requires local approval. false keeps automatic creation.
confirm_creation = true
```

Run locally, verify the full path and type `yes` only for a new installation.
Enter declines. If you expected existing inventory, stop and restore a
verified backup. Complete this step before scheduling unattended startup.
Setting a password alone does not approve database creation.

### Select the access mode

The inventory example requires the business database and authentication. The truly no-login example is the base starter; disabling inventory authentication deliberately stops startup. For a single administrator with anonymous browsing:

```toml
[authentication]
# Use "password" for one administrator or "accounts" for named users.
mode = "password"
# true requires login. false permits anonymous reading of open pages.
require_login = false
```

Set `require_login = true` to require the shared password for every page (the default inventory behavior). Guests cannot modify records or export. For individual accounts:

```toml
[authentication]
# Use "password" for one administrator or "accounts" for named users.
mode = "accounts"
# true requires login. false permits anonymous reading of open pages.
require_login = true
```

Leave `[features]` with both `authentication = true` and `database = true`. The app uses the following named-account policy:

| Role | Browse/search | Add/edit | Export | Delete | Manage accounts |
| --- | --- | --- | --- | --- | --- |
| Viewer | Yes | No | No | No | No |
| Editor | Yes | Yes | Yes | No | No |
| Admin | Yes | Yes | Yes | Yes | Yes |

The server enforces each role on the relevant routes, including direct requests. Login redirects to the catalog. In named mode the Admin creates accounts using Manage accounts at `/admin/users`; each person then logs in with their own username/password. Users change their own passwords at `/account/password`. No signup or email service.

## Administrator

- Use local settings.toml to change server.host, server.port, server.open_browser and app.name. The default data location is the per-user inventory-example directory, or pass an absolute --data-dir.
- app.settings.page_size (1–100) controls the records shown per page. database.filename can be chosen before first database creation, not after.
- The default bind address is loopback. To allow other office computers to access it, deliberately set `server.host` to the intended LAN interface (or `0.0.0.0`) in settings and restrict the host firewall to intended LAN clients. Visitors open `http://<server-name-or-LAN-IP>:5003/` (or your chosen port). No installation on viewer PCs is needed.
- HTTP is unencrypted; use a normal trusted HTTPS reverse proxy and authentication.secure_cookie=true for sensitive deployment. Protect the local data directory.
- Stop the server before running `--set-password` and restart after password rotation. In Windows Task Scheduler or a Linux systemd service, run the absolute executable with the same `--data-dir` and `--non-interactive` under the intended service account. Initialize credentials locally first. Unattended startup now suppresses browser launch even when `server.open_browser` is true. For interactive startup use `--open-browser` or `--no-browser` to override the setting for one run.
- Keep the data directory private. Do not distribute or serve it over the web or place SQLite on an SMB/NFS network share. Use the actual database backup command, not Excel export, for recovery.

The inventory tag is unique (Unicode case-insensitive); duplicate display names are allowed. Search is case-insensitive for tag, name, location and status, sort and pagination are provided. Edit/delete confirmations carry the original revision so concurrent changes are not silently overwritten.

### Export matching equipment

Admins and Editors can choose **Export XLSX** or **Export CSV** after applying
filters and ordering. Both include inventory tag, name, location and status
for every matching page, up to 10,000 records. Narrow the search for larger
result sets. Viewers and anonymous visitors cannot export.

Use CSV for UTF-8 data interchange. A spreadsheet may reinterpret values such
as leading-zero tags. CSV rejects text starting with `=`, `+`, `-` or `@` after
whitespace, including international phone numbers beginning with `+`. The app
shows an error without downloading a partial file. Choose XLSX to keep those
values as literal text.

## Accounts and recovery

Named-account administrators can create, edit, disable, reset or delete accounts. The last enabled Admin cannot be removed, disabled or demoted. Share any administrator-set password securely and have the recipient change it. Sessions in named mode expire on restart and after password changes or edits to that account.

- **Display name** is optional (100 characters). The header falls back to the username, which remains the sign-in name.
- **Notes** are visible to administrators in the editor. They allow 2,000 plain-text characters. Keep secrets out of notes and protect database backups.
- **Last successful sign-in** is optional. Add `track_last_login = true` to the existing `[authentication]` section of `settings.toml` and restart. Administrators see a UTC time or “No recorded login” in the list and editor. Setting it to `false` hides the field and stops collection after restart. Previously recorded values remain stored. A failed timestamp write allows login and logs a warning.
- Inventory uses roles alone. A derived app can declare access scopes and enforce them in its own handlers.

To reset a shared password, stop the server and run the executable with `--data-dir` (if used) and `--set-password`. For a named account, also add `--username existingname`; that resets only that account's password without changing its role or status. Restart the server. Missing or corrupt established credential stores require restoration, not recreation. Starting explicitly in account mode does not modify existing shared-password credentials or equipment. Review the access policy and back up data before changing modes; the original single-password mode remains compatible.

## Storage, backup and upgrades

Persistent data is on the server. By default it is in `%LOCALAPPDATA%/inventory-example` on Windows or `$XDG_DATA_HOME/inventory-example` (fallback `~/.local/share/inventory-example`) on Linux.

- `inventory.sqlite` (or the configured filename): equipment records.
- `auth.json`: shared administrator password hash and session signing key.
- `.starter-accounts.sqlite`: named accounts, password hashes, roles, profile fields and any saved sign-in times.
- `settings.toml`: local configuration. The commented reference file `settings.example.toml` lists every available setting for this example and regenerates if deleted. Active settings are never rewritten; delete only the reference to refresh its descriptions.

Always use the same path for launch, password setup and backups. For an upgrade, stop all writers, preserve settings/credentials and verified database snapshots, extract the new package into another program directory, and start it with the same data path. Normal startup upgrades older account stores to schema v5 even if sign-in tracking is off. Keep the old snapshots if you may need to run an older executable. The app applies supported business migrations transactionally; a missing established store or incompatible schema stops startup. Never delete an established database to force a fresh one.

Run the executable with `--backup` plus the same data directory option. It creates separate checked snapshots of the equipment database in `backups/` and the named account store in `backups/accounts/` when accounts are enabled. Preserve private `settings.toml` and retained `auth.json` separately. For recovery rehearsals, restore copies under the actual filenames above in a separate data directory with matching settings; run at a different port or stop the live server. If restoring to the live installation, stop all writers first, preserve the current files and sidecars, and verify recovery copies before replacement. Old snapshots lose changes made since the backup; never overwrite a running database. Keep all credential snapshots private.

See the [guide index](https://github.com/stef-k/WebApp-Starter/blob/main/docs/index.md) for deployment, scheduled backups, HTTPS and troubleshooting.

## Developer

For an optional Word export, see the [editable inventory template and route](https://github.com/stef-k/WebApp-Starter/blob/main/docs/word-templates.md).

The example owns its defaults, schema, routes, validation, UI and business rules.
See [access scopes and record checks](https://github.com/stef-k/WebApp-Starter/blob/main/docs/access.md)
for finer control. The [helper reference](https://github.com/stef-k/WebApp-Starter/blob/main/docs/helpers.md)
shows how to reuse the list navigation and downloads.

To use inventory as a starting point, work in a fresh source project.
Move its demonstration `app/` aside and copy `examples/inventory/app/` into
its place. Combining the folders leaves two migrations numbered 0001.
Set your own application ID and name in the copied defaults before first
run. Keep the ID stable after deployment and append new numbered migrations.

Build a demonstration archive from the source project with one of these commands.

    sh build.sh --example inventory
    # Windows PowerShell
    .\build.ps1 --example inventory
    # Cross-platform Python
    python scripts/build_example.py

This builds the example in a fresh temporary source directory with the same core
and native build pipeline. Windows produces a ZIP. Linux produces a tar.gz
retaining executable permissions. No user data or credentials are bundled.

## Find a rejected CSV export

Inventory starts with application logging off. Add this setting to the data
folder's `settings.toml` under the existing features table or create it once.

```toml
[features]
# true enables private rotating application diagnostics. false disables them.
logging = true
```

Restart and sign in as an administrator. Add an item with tag `=1+1` and
export a selection containing that item as CSV. The page suggests XLSX and
shows a reference. Search for that reference in `logs/application.log` in
the private data folder. The WARNING event identifies the rejected CSV
export without recording the tag. Use XLSX to keep the value as literal text.
With logging disabled or filtered above WARNING the same guidance appears
without a reference. Keep logs accessible only to the service account and
administrators. Set `logging = false` and restart to stop writing new events.
