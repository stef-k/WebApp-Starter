# Equipment Inventory example

This standalone application demonstrates WebApp-Starter's core without modifying its existing bootstrap, auth, database or configuration utilities. It is an **example**, not a production replacement for a particular office's database.

The compiled Windows or Linux program is configured at runtime, just like the starter. Run the native launcher or webapp executable. First start prompts for a local administrator password (at least 12 characters). The database initializes empty; no real records are included. The server prints the URL and persistent data path. Default is loopback-only.

## Administrator

- Use local settings.toml to change server.host, server.port, server.open_browser and app.name. The default data location is the per-user inventory-example directory, or pass an absolute --data-dir.
- app.settings.page_size (1–100) controls the records shown per page. database.filename can be chosen before first database creation, not after.
- Both database and authentication are required for this app. Default authentication.require_login=true protects everything. To intentionally allow public reading, set it to false; add, edit, delete and export still require authorization. Default `authentication.mode="password"` retains the single administrator mode. Set `mode="accounts"` under `[authentication]` to enable named Admin, Editor and Viewer accounts.
- HTTP is unencrypted; use a normal trusted HTTPS reverse proxy and authentication.secure_cookie=true for sensitive deployment. Protect the local data directory.
- Stop the server before running --set-password and restart after password rotation. Scheduled services use --non-interactive. Use --backup to create a checked SQLite snapshot in backups/, not an Excel export as a database backup.
- Never delete the established database. Read the starter README for migration/backup recovery guidance.

The inventory tag is unique (Unicode case-insensitive); duplicate display names are allowed. Search is case-insensitive for tag, name, location and status, sort and pagination are provided. Edit/delete confirmations carry the original revision so concurrent changes are not silently overwritten. Excel export includes all matching records (not just one page) up to 10,000 rows as literal values.

## Named accounts (optional)

Before first launch, set the account mode in local settings (from the bundled reference as needed), then start interactively and choose the initial `admin` password. Log in and select Manage accounts to create, edit, disable, reset or delete users. Viewers can search and read; editors can additionally add, edit and export; admins can also delete records and manage accounts. The last enabled admin cannot be removed or demoted. Each user can change their password. A local `--set-password --username existingname` resets that account only, with the server stopped. Starting in account mode does not modify existing shared-password credentials or equipment. Review the intended policy before changing modes; default remains compatible with existing inventory installations.

`--backup` creates separate checked snapshots of the equipment database and `.starter-accounts.sqlite` in named mode (account snapshots in `backups/accounts/`). To verify recovery, restore copies under those actual database filenames in a separate data directory with the matching settings; never overwrite a live database. Stop the app before coordinated backups/restores. Keep account snapshots private. Sessions in named mode expire on restart and after password, account-status or role changes. Use HTTPS for sensitive access.

## Developer

The example app owns its defaults, schema, routes, validation, queries, UI and business rules. It calls the existing services through core.security.roles_required and has_role, core.database.get_database and core.excel.to_xlsx. The core is not an inventory-specific framework. Copy app/ into an independent starter checkout to make an app of your own; replace the demonstration tests with tests for your app. Keep app.id stable once deployed and append new numbered migrations rather than rewriting the existing ones.

Build a demonstration archive from the original starter checkout using:

    sh build.sh --example inventory
    # or Windows PowerShell:
    .\build.ps1 --example inventory
    # or the underlying cross-platform command:
    python scripts/build_example.py

This builds the example in a fresh temporary source directory with the same core and native build pipeline. Windows produces a ZIP; Linux produces a tar.gz retaining executable permissions. No user data or credentials are bundled.

