# Which settings file should I edit?

**Running an installed app?** Edit `settings.toml` in the data folder printed
at startup and restart the app. You only need the values you want to change.
For example, to change the listening port without affecting login or storage,
add the following table or edit the port in the existing table.

```toml
[server]
# Choose an unused integer port from 1 to 65535.
port = 5010
```

Open the printed URL after restarting. To revert, remove just the override
and restart. Keep the file even when empty. Deleting it from an established
installation stops startup to prevent an unintended reset.

## Common installation choices

Edit the key under its existing table in `settings.toml`. Add the table only
if it is missing. To change one launch without editing the file, use a
[browser flag](running.md#choose-whether-to-open-a-browser).

| Goal | Table | Key and values |
| --- | --- | --- |
| Open the browser on the host | `[server]` | `open_browser = true` or `false` (default). Unattended runs always skip it. |
| [Choose the shared UI language](presentation.md#change-the-language-of-the-shared-ui) | `[app]` | `locale = "en"` or an exact language code included in your build. |
| [Require local approval](#require-approval-for-a-new-database) | `[database]` | `confirm_creation = true` or `false` (default). Applies only with the business database enabled. |
| [Record application errors](#application-diagnostics) | `[features]` | `logging = true` or `false`. Generated projects enable it by default. |

Keep translations in the application source. The developer also chooses
which pages use [interactive forms and search](helpers.md#browser-helpers).
These controls need no installation settings.

## Find the active folder

Pass the same absolute path to every launch and maintenance command. For
example, after setting up the app, stop it and check the edited settings.

```sh
./run.sh --data-dir /srv/orders/data --check-config
```

```powershell
.\run.cmd --data-dir C:\Orders\Data --check-config
```

This checks configuration, setting descriptions and route registration without
writing installation files. It cannot replace a test
launch, a database migration or first-time password setup. Without an explicit
folder, see [per-user locations](running.md#package-selection-and-settings).
Give each application its own data folder, including on shared hosts.
The hidden `.initialized` file records the app ID. If startup reports that
the folder belongs to another application, check the launcher's `--data-dir`
and the ID used to build the app. Keep the marker and original data intact.
For a separate application, choose a new empty folder.

## How defaults reach a deployment

At startup the app loads three files in order. **The last value supplied
for each key wins.** Other keys in the same section keep their earlier values.

1. `core/defaults.toml` supplies the framework defaults.
2. `app/defaults.toml` overrides them for this application.
3. `settings.toml` in the data folder overrides them for this installation.

For example, if the core sets port 5003 and the app sets 5004, the local
override above selects 5010. Removing that one line restores 5004. The
thread count stays unchanged throughout. Restart after local edits. To ship
changed source defaults, rebuild the executable. Existing overrides still win.

The merged settings must pass validation. For example, `app.id` cannot be
changed locally and an application can require a feature to remain enabled.

## Files you may encounter

| File | Who edits it | What it does |
| --- | --- | --- |
| `core/defaults.toml` | Framework maintainer | Supplies the base values and expected types. |
| `app/defaults.toml` | App developer | Sets identity, features, business defaults and available scope keys before building. |
| `settings.toml` | Operator | Overrides selected values on this installation. |
| `app/settings-help.toml` | App developer | Optional descriptions for custom settings. It supplies no runtime values. |
| `settings.example.toml` | Generated | Shows documented defaults. Editing a reference copy has no effect. |

For example, the core disables SQLite, inventory enables it and the operator
can change the port without repeating either database setting. Inventory
rejects an override that disables its required database. Identity stays fixed
in the app. An operator can translate existing scope labels.

## Require approval for a new database

For a deployment that must never create a business database unattended, set
these defaults in `app/defaults.toml` before building. This also covers a
mistyped or missing data folder. An override in `settings.toml` protects
only the folder containing it. Merge keys into existing sections.

```toml
[features]
# true enables the business database. false ignores confirm_creation.
database = true

[database]
# true requires local approval for creation. false keeps automatic setup.
confirm_creation = true
```

The default is `false`. See [first startup and recovery](running.md#confirm-database-creation)
before enabling unattended startup.

## Application diagnostics

Projects created with `create.py` enable logging in `app/defaults.toml`.
The base demo, inventory and existing apps without an override default to
off. To enable it locally, merge these values into `settings.toml` and restart.
Each table header should appear only once.

```toml
[features]
# true enables private rotating application diagnostics. false disables them.
logging = true

[logging]
# Minimum severity. DEBUG, INFO, WARNING, ERROR or CRITICAL.
level = "INFO"
# Maximum file size in MiB, integer 1–100.
max_size_mb = 1
# Number of older files to retain, integer 1–10.
backup_count = 2
```

All settings are validated even when disabled. Set `logging = false` under
`[features]` and restart to stop collection. Existing files remain in place.
See [diagnostics](diagnostics.md) for permissions, retention and troubleshooting.

## Keep the reference useful

For a new setting, put a comment with the type and allowed values above its
default, [supply operator help](development.md#document-app-specific-settings)
and validate it in your app. Build again and refresh the source reference
from `dist/webapp/settings.example.toml`. A package includes its own reference.
At startup a missing data-folder reference is generated from bundled defaults.
To refresh that copy, remove only `settings.example.toml` and restart.

## Package custom resource folders

By default the build includes `app/static` and `app/templates`. To move both,
rename the directories in your source project and add this table to
`app/defaults.toml` before rebuilding.

```toml
[paths]
# Relative public asset directory inside app/, separate from templates.
static = "ui/public"
# Relative template directory inside app/, separate from public assets.
templates = "ui/views"
```

Use forward slashes even on Windows. In a double-quoted TOML string,
`\t` means a tab. For example, write `"ui/templates"` for a nested folder.
Run `--check-config` after changing paths. If it names a required template,
check the selected folder and confirm the file shipped in your package.

This packages `app/ui/public` and `app/ui/views` in their original locations.
Keep private files out of both directories. A local `settings.toml` override
can select an existing packaged folder but cannot add files. Extract the
archive and check the actual content of `/` and `/about` before shipping.
