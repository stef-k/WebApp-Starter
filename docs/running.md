# Run and upgrade a package

This guide ships in the starter package. Related guides and scripts are
in the [source distribution](https://github.com/stef-k/WebApp-Starter/tree/main/docs).
Use the version matching your installed application.

## Quick start for users and administrators

Use the package supplied by your application developer or choose a download
from [WebApp-Starter releases](https://github.com/stef-k/WebApp-Starter/releases).
Match the archive to the computer running the server. Builds target Windows
x86-64, Linux x86-64 and Linux ARM64. Visitors only need a browser.

- **webapp-starter:** starts as a public static/dynamic demonstration, with optional database and authentication disabled.
- **inventory-example:** working equipment catalog with search, CRUD, and both XLSX and CSV exports. It requires the business database and authentication; anonymous browsing is optional. It deliberately refuses to start if either required service is disabled.

Extract the entire archive into a new program folder. Open a terminal there
and run `.\run.cmd` on Windows or `./run.sh` on Linux. Inventory asks for
the first administrator password in that terminal. Python is included.

For a new deployment, choose an empty local data folder. Pass its absolute
path with `--data-dir` on every launch. To customize the first start,
put your overrides in `settings.toml` there before starting the server.
Keep an existing deployment's files in place.

On first use with authentication, set a password in the local terminal.
Press Ctrl+C at either password prompt to cancel. Run the same command
again to retry. If [database approval](#confirm-database-creation) was
required, check the displayed path again before accepting.
The server then prints the URL, normally `http://127.0.0.1:5003/`.
Visitors use a browser. For other computers, configure
[LAN access](#deployment-upgrading-and-releases) first. Press Ctrl+C to stop.

### Choose whether to open a browser

By default, the server prints the local URL and data folder after successful
setup. Set `server.open_browser = true` to also open the URL on the server
computer. The server starts the browser in the background so it can serve
requests immediately and shut down independently. If the browser fails
to launch, the server stays up. Open the printed URL manually.

| Launch example | Effect for this run |
| --- | --- |
| `.\run.cmd --open-browser` | Open the local browser on a Windows desktop. |
| `./run.sh --no-browser` | Skip the browser on Linux while allowing setup prompts. |
| `./run.sh --non-interactive` | Skip both prompts and browser launch. Initialize credentials first. |

Both launchers and the executable accept the same flags. Keep your usual
`--data-dir`. Overrides leave installation settings and application code's
view of them unchanged. Use only one browser flag per server run.
`--non-interactive` allows `--no-browser` and rejects `--open-browser`.

**Upgrade note** — Earlier versions could open a browser with
`--non-interactive`. If you relied on this for a desktop shortcut, remove
`--non-interactive` and use `--open-browser` instead.

Maintenance commands never launch a browser and reject either browser flag.
You can run `--check-config` and `--backup` unattended. `--set-password`
requires interactive input. Invalid combinations print usage and exit with
code 2 before making changes.

### Choose an access policy

| Mode | `features.authentication` | `authentication.mode` | `authentication.require_login` | User journey |
| --- | --- | --- | --- | --- |
| Public | `false` | ignored | ignored | Open the site; no login or credential store. |
| Single administrator, anonymous viewers | `true` | `"password"` | `false` | Guests browse; admin logs in to manage protected features. |
| Named accounts | `true` | `"accounts"` | `true` | Admin creates users; each user logs in as Admin, Editor or Viewer. |

A shared-password site can also set `require_login = true` to make the entire site private. Named-account mode can intentionally allow anonymous access to otherwise open views with `require_login = false`. App-specific route checks always apply; the setting alone does not determine who may write or export. [Authentication and route examples](#optional-authentication) cover each mode.

On small screens open the navigation menu to find **Theme** and account actions. Auto follows your operating system. Light and Dark override it in this browser for this app. If browser storage is disabled, the selection lasts for the current page. All visual assets ship locally.

## Package selection and settings

Linux builds target Ubuntu 22.04 with glibc 2.35. Choose `linux-aarch64` for ARM64 or `linux-x86_64` for x86-64. ARM64 testing covers Ubuntu. Verify Raspberry Pi hardware and Raspberry Pi OS separately. Check the package on your target system before deployment.

The startup banner shows the data directory. Without `--data-dir`, the
application ID in the package determines the default location.

| Platform | Default folder |
| --- | --- |
| Windows | `%LOCALAPPDATA%/<app-id>` |
| Linux | `$XDG_DATA_HOME/<app-id>` or `~/.local/share/<app-id>` |

The starter uses `webapp-starter`. Generated projects have distinct IDs.
Keep a separate folder for every app. Edit only `settings.toml` in this
folder. Copy individual keys from `settings.example.toml` to keep inheriting
other defaults. To refresh the data-folder reference, remove only
`settings.example.toml` and restart. See [settings precedence](configuration.md).

For example, edit settings.toml and restart, without recompiling:

```toml
[server]
# Choose an unused integer port from 1 to 65535.
port = 5004
# true opens a browser on the host for interactive startup, false skips it.
open_browser = true

[app]
# Nonblank display name.
name = "My Office App"

[app.settings]
# Text for the starter About page.
about_text = "This text is controlled by configuration."
```

Restart the starter and visit `http://127.0.0.1:5004/about` to see the changes.
The static homepage keeps its own text. Only developers choose `app.id`,
before deployment. If an established installation loses `settings.toml`,
restore it from backup. To validate settings and routes after initial setup,
pass `--check-config` with your usual data directory. The check neither starts
the server nor migrates data.

In named-account mode, `--check-config` exits with code 2 if the account
database has SQLite sidecars (`-wal`, `-shm` or `-journal`). Even a read-only
SQLite connection can change these files. Stop the service and retry the
check. If files remain after an interruption, use normal startup for SQLite
recovery, stop the app cleanly and check again. Keep the database and its
sidecars together. Never delete them to force a check.

After an interrupted account update, an inactive rollback journal (`-journal`)
can survive a clean restart. If it remains, wait until the next routine account
update, then stop the service and retry `--check-config`. Avoid editing accounts
just to clear the file. The check still exits with code 2 if any sidecar remains.

## Optional authentication

The same application can support three access modes: public (authentication disabled), a shared administrator password (anonymous browsing optional), or named accounts with fixed roles. Choose supported modes in the app defaults and administrator settings. A business app may require particular features or modes and reject an incompatible override. A private shared-password site can also require authentication for every page.

### Public site

```toml
[features]
# true enables the selected login mode. false disables login.
authentication = false
# true enables local SQLite. false disables the business database.
database = false
```

This is the base starter's default. The database is independent: set `database = true` if a public dynamic app needs persistent business data. A protected route remains closed when authentication is disabled.

### Single administrator password

Set the app defaults or edit local `settings.toml` while the server is stopped. For the catalog-style journey (anonymous browsing and protected administration):

```toml
[features]
# true enables the selected login mode. false disables login.
authentication = true

[authentication]
# Use "password" for one administrator or "accounts" for named users.
mode = "password"
# true requires login. false permits anonymous reading of open pages.
require_login = false
# Session lifetime in whole minutes from 1 to 1440.
session_minutes = 30
# Use true behind HTTPS. Use false for local HTTP.
secure_cookie = false
```

The first interactive launch asks for a password twice. Enter at least 12
characters. There is no default password. Sign in at `/login` without a username.

To initialize or rotate the password, stop the server. Run the launcher
with `--set-password` and the usual `--data-dir`. Restart to invalidate old
sessions. Protect `auth.json`, which holds the password hash and session key.
Restore damaged credentials from a private backup.

With `require_login = false`, check that visitors can read the intended
pages. The starter still protects `/admin`. Developers must protect each
write route explicitly. See [roles and permissions](access.md). For a service,
initialize credentials locally first and launch with `--non-interactive`.

### Named accounts and lightweight RBAC

For individual logins, merge these keys into the corresponding tables.

```toml
[features]
# true enables the selected login mode. false disables login.
authentication = true

[authentication]
# Use "password" for one administrator or "accounts" for named users.
mode = "accounts"
# true requires login. false permits anonymous reading of open pages.
require_login = true
# Session lifetime in whole minutes from 1 to 1440.
session_minutes = 30
# Use true behind HTTPS. Use false for local HTTP.
secure_cookie = false
# true records the latest successful named login. false stops collection.
track_last_login = false
```

Set `track_last_login = true` in the existing `[authentication]` section of `settings.toml` and restart to show **Last successful sign-in** in the administrator account list and editor. Each successful named web login replaces one UTC timestamp (for example, `19/03/2025 08:42 UTC`). “No recorded login” means no timestamp has been saved. Existing accounts start with that value after the automatic startup upgrade.

Set it back to `false` and restart to hide the field and stop collection. Saved values remain in the account database and its backups. Ordinary page visits leave the timestamp unchanged. Tracking stores no history or IP addresses. A failed timestamp write logs a warning and allows sign-in, so the value can be stale.

Named accounts use a separate `.starter-accounts.sqlite` file, even when
the business database is disabled. Start interactively to set the password
for `admin`. To choose another initial username, use the launcher with
`--set-password --username myadmin` and the deployment's `--data-dir`
before the first start.

1. Log in at `/login`. Open **Manage accounts** at `/admin/users`.
2. Create an account and choose Admin, Editor or Viewer. Usernames start
   with an ASCII letter or digit and accept letters, digits, dots, underscores
   and hyphens up to 64 characters. They are case-insensitive.
3. Share the temporary password privately. The recipient can change it at
   `/account/password`. Users cannot sign themselves up.
4. To reset a forgotten password, use the account editor. For local recovery
   with the server stopped, use the same password command and the existing
   username. This preserves the role and enabled status.

Administrators can edit, disable or delete accounts. Keep at least one
enabled Admin. Restore a damaged account database from backup.

Administrators can set an optional **Display name** of up to 100 Unicode characters after trimming whitespace. Names can be shared. The signed-in header shows the display name and the account list keeps the unique username alongside it. Leave the field blank or clear it to follow the current username, including after a rename. Continue signing in with the username.

Administrators can add optional **Notes** when creating or editing an account. Use up to 2,000 plain-text characters across multiple lines. Clear the field and save to remove the note. Saving an edit revokes that account’s sessions, even when only the note changes. Notes are private to administrators in the web interface. They are stored as plain text in the account database and its backups, so keep secrets out of them.

Editing, disabling or deleting a named account ends its existing sessions.
A password change or reset also ends those sessions. Requests already
underway may finish. Restarting the server signs out all named users.

Before switching modes, stop the server and back up settings and both
credential stores. Each mode keeps its credentials separately. Check or
reset the shared password before returning to password mode.

### Optional access scopes

For separate teams or locations, see the [scope examples](access.md#optional-access-scopes).

### Authentication backups

Stop writers before backing up related account and business records.
Run the launcher with `--backup` and the usual `--data-dir`. It prints the
path for each enabled SQLite store. Named snapshots go in `backups/accounts/`.
Keep `auth.json`, settings and trusted Word templates separately. Protect
these copies as carefully as the live data. The snapshots are independent.

## Optional SQLite and backup

Add these values to settings.toml (merge into any existing feature table):

```toml
[features]
# true enables local SQLite. false disables the business database.
database = true

[database]
# Choose a local .sqlite or .db filename before first launch.
filename = "app.sqlite"
```

On first launch the starter creates an empty items table. Keep the database
on local disk and leave the filename unchanged after initialization. The app
reserves the configured port before upgrading either SQLite store. It starts
serving requests after preparation succeeds. Business migrations run in order. A missing established database or an incompatible
version stops startup.

Use `--backup` to create a checked snapshot under `backups/`. Keep a second
copy off the server. Never copy a live SQLite file on its own. Check
[restore steps](backups.md#prove-recovery-in-isolation) before cutover.

### Confirm database creation

Set [`database.confirm_creation = true`](configuration.md#require-approval-for-a-new-database)
to require a person at the local console before creating the business
database. This works with public sites, one password or named accounts.
It does nothing when `features.database` is false.

Start normally with your intended absolute `--data-dir`. Once the port is
available, check the full database path. Approve an empty database only
after checking the destination and backups. Type `y` or `yes` (case and
surrounding spaces are ignored). Enter declines. The prompt accepts English
answers only. Applications needing localized shortcuts such as Greek
answers must decide how to support them before adopting this option.

- A new folder, empty folder or valid `settings.toml` alone requires approval.
  Credential setup follows approval if needed.
- A folder prepared by `--set-password` also requires approval. Expect
  `settings.toml`, matching `.initialized` and either `auth.json` with
  `.auth-initialized` or `.starter-accounts.sqlite` with
  `.accounts-initialized` and an enabled administrator. Only
  `settings.example.toml` may also be present. The starter reuses valid
  credentials. The warning matters because if every database trace has
  disappeared, this folder can look just like an interrupted first setup.
- An existing database goes through the normal identity, version and
  migration checks without a creation prompt. A missing database with
  markers, SQLite sidecars or unexpected files stops startup. Inspect the
  folder and [restore a verified set](backups.md#prove-recovery-in-isolation)
  or choose a separate empty directory for a genuinely new installation.

Approval needs an interactive terminal for input and error messages.
Standard output must be open but can be redirected. When approval is
required, the app exits with status 2 before setup if you redirect input,
close any standard stream, decline or interrupt the prompt, or use
`--non-interactive`. Run locally to retry. `--check-config` and `--backup` never grant
approval. `--set-password` provisions or resets credentials independently.

Startup and `--set-password` briefly reserve the folder with
`.starter-setup.lock`. If another process is setting up, let it finish.
If the lock remains, stop all processes using the folder, inspect the
published files and remove only the abandoned lock directory once safe.
A failed setup may leave files in place. Check them before retrying.
Approval is never remembered for a later creation attempt. The lock is
released before serving and does not coordinate running servers.

### Optional attachments

For apps with attachment routes, set `uploads = true` alongside `database = true`
under `[features]` and restart. Staging requires a signed-in session. See the
[developer example](uploads.md) for role and record checks. Stock apps
have no upload endpoints. Turning uploads off preserves the data.

New files can be up to **25 MiB each**. To change the limit, add or update
this section in the active `settings.toml` and restart the app.

```toml
[uploads]
# Whole MiB per new file, from 1 to 100.
max_file_size_mb = 25
```

Use a whole number from 1 to 100. For example, set it to 10 for 10 MiB.
Existing attachments remain available. If you use a reverse proxy, allow
room for [the entire form submission](https.md#upload-request-size).

After uploads have been enabled, keep each business snapshot together with
its matching `.uploads/` directory, even if uploads are now disabled. Require
a successful command and a `COMPLETE` file in that directory. Restore its
data files into an empty private `uploads/` directory beside the restored
database. Check the [recovery procedure](backups.md#attachment-backups)
before using the restored instance. When the business database is disabled,
preserve the database and uploads together separately while stopped.

## Deployment, upgrading and releases

The application does not need to be installed system-wide. Extract the appropriate native archive in a program directory, run the launcher or executable and use the URL it prints. Keep an explicit stable local data location for deployments. Choose the archive matching the host OS and architecture. The starter and inventory example each have separate Windows x86-64, Linux x86-64 and Linux ARM64 packages.

All persistent state lives on the **host**, not on the users' browser PCs. A deployment has the following files as applicable:

| File or directory | Purpose |
| --- | --- |
| `settings.toml` | Active administrator overrides. |
| `settings.example.toml` | Regenerable configuration reference. |
| `auth.json` | Shared-password hash and session signing key. |
| `.starter-accounts.sqlite` | Named account identities, hashes, roles, status and revisions. |
| `app.sqlite` / configured database filename | Application-owned records, independent of accounts. |
| `documents/` | Optional trusted Word templates. Back up and restore separately from SQLite and uploads. |
| `uploads/` | Private attachments and staged files when enabled. |
| `backups/` | Business snapshots with matching attachment directories when applicable, plus account snapshots under `backups/accounts/`. |

The host service account needs appropriate access to the data directory. Restrict its permissions to that account and authorized administrators. Neither the database nor this directory should be exposed as static assets or a network share. Default directories are per-user; a service running under a different Windows account has a different default directory, so choose an explicit absolute path.

For access from other computers, explicitly set the binding and port in local `settings.toml`:

```toml
[server]
# Use a hostname or IP. 127.0.0.1 is local, 0.0.0.0 binds all IPv4 interfaces.
host = "0.0.0.0"
# Choose an unused integer port from 1 to 65535.
port = 5003
# true opens a browser on the host for interactive startup, false skips it.
open_browser = false
```

The wildcard `host = "*"` lets Waitress listen on all available interfaces.
For both `"*"` and `"0.0.0.0"`, the URL printed and opened on the server uses
`127.0.0.1`. For `"::"` it uses `[::1]`. These local browser addresses leave
the configured listener unchanged.

`--check-config` validates settings offline. If startup reports a problem with
`server.host` and `server.port`, check that the hostname still resolves to an
address on this computer. After a rename, update the hostname or use the
intended local IP address in `settings.toml`. Verify the port is available
and restart the app.

Bind only on an intended interface and restrict the host firewall to intended LAN clients. Visitors open `http://<server-name-or-LAN-IP>:5003/` in their browser. The stock server listens on loopback by default. For sensitive authenticated access, use a trusted HTTPS reverse proxy and set `authentication.secure_cookie = true`; do not expose unencrypted credentials/session cookies across an untrusted network. If using a proxy on the same host, prefer keeping the origin listener on loopback. Keep the data and service private.

For a service or scheduled task, follow the [unattended startup guide](deployment.md) in the source tree. It includes a systemd unit, Windows Task Scheduler settings and verification steps.

For related operating tasks, see [scheduled backups](backups.md), [LAN HTTPS](https.md) and [bounded startup logs](diagnostics.md).

For unattended start, use the same local account and absolute `--data-dir` every time. Initialize authentication in an interactive terminal first. Pass `--non-interactive` to suppress both password prompts and browser launch.

Example administrative commands (change paths to your own installation):

Windows:
```powershell
& 'C:\Office\WebApp\webapp.exe' --data-dir 'C:\OfficeData\WebApp' --non-interactive
```

In Task Scheduler use the absolute executable as the program and the two flags as arguments, under the intended server account. Use a protected data directory and allow only an intended LAN binding in the firewall.

Linux:
```sh
/opt/webapp/webapp --data-dir /var/lib/webapp --non-interactive
```

For a systemd service use that command as ExecStart, run under a dedicated non-root service account with permission only to the chosen local data directory, and use Restart=on-failure. For a personal user service choose a data path within that user's local home instead. Do not copy SQLite over an SMB/NFS network share. Configure a trusted HTTPS reverse proxy for sensitive authenticated remote access.

### Upgrade without moving data

1. Pause edits and scheduled writes. Use --backup for a verified SQLite snapshot. Also preserve any trusted `documents/` templates, the small private settings/credential files and the original program package. If neither the business database nor named accounts is enabled, there is no active SQLite store to snapshot. Back up active settings and any retained credential state separately.
2. Stop the old application and every database writer. Verify that it has shut down. Never run old and new application versions side by side against live data during cutover.
3. Extract the new package into a separate program directory. Keep the **same** absolute --data-dir and application id; do not copy old configuration into the public static directory.
4. Run the new program once interactively. It validates existing data and applies ordered SQL migrations transactionally. A missing configured database or incompatible version stops startup. Existing settings and credentials are not overwritten.
5. Verify the records and ordinary user workflows. If needed, a deleted settings.example.toml is regenerated from the new defaults on startup; an existing reference stays as-is until deliberately removed. Never delete active settings.toml.

The server reserves the configured port before applying business database
migrations. If the port is busy, the business schema stays unchanged.
The app starts handling requests only after preparation succeeds.

Normal startup in named-account mode upgrades account schemas v1–v4 to
v5, even with sign-in tracking disabled. This also applies to restored copies.
Existing notes, declared scope assignments and display names survive.
New fields start empty. A blank display name falls back to the username.
The first tracked sign-in supplies the timestamp.

Before starting the new version, `--check-config` reports a pending account
upgrade and `--backup` can still snapshot the old store. Neither command
performs the migration. Account and business databases upgrade independently.
Keep a pre-upgrade backup for use with the old executable.

If upgrading fails, inspect the reported error. A transactional migration failure rolls back the SQL changes. If a newer schema has successfully been applied, an older executable refuses to start against it. Do not try to downgrade the database by editing its version number.

Test recovery in a **new, private folder**. Restore settings, credentials,
trusted templates, the business snapshot under its configured filename,
matching attachments and any named account snapshot as `.starter-accounts.sqlite`.
Check every expected file before launch. Bind the copy to loopback on a
different port and verify known records and downloads. An older snapshot
does not include subsequent edits.
