# Equipment Inventory example

This standalone application demonstrates WebApp-Starter's core without modifying its existing bootstrap, auth, database or configuration utilities. It is an **example**, not a production replacement for a particular office's database.

The compiled Windows or Linux program is configured at runtime, just like the starter. Run the native launcher or webapp executable. First start prompts for a local administrator password (at least 12 characters). The database initializes empty; no real records are included. The server prints the URL and persistent data path. Default is loopback-only.

## Administrator

- Use local settings.toml to change server.host, server.port, server.open_browser and app.name. The default data location is the per-user inventory-example directory, or pass an absolute --data-dir.
- app.settings.page_size (1–100) controls the records shown per page. database.filename can be chosen before first database creation, not after.
- Both database and authentication are required for this app. Default authentication.require_login=true protects everything. To intentionally allow public reading, set it to false; add, edit, delete and export still require login.
- HTTP is unencrypted; use a normal trusted HTTPS reverse proxy and authentication.secure_cookie=true for sensitive deployment. Protect the local data directory.
- Stop the server before running --set-password and restart after password rotation. Scheduled services use --non-interactive. Use --backup to create a checked SQLite snapshot in backups/, not an Excel export as a database backup.
- Never delete the established database. Read the starter README for migration/backup recovery guidance.

The inventory tag is unique (Unicode case-insensitive); duplicate display names are allowed. Search is case-insensitive for tag, name, location and status, sort and pagination are provided. Edit/delete confirmations carry the original revision so concurrent changes are not silently overwritten. Excel export includes all matching records (not just one page) up to 10,000 rows as literal values.

## Developer

The example app owns its defaults, schema, routes, validation, queries, UI and business rules. It calls the existing services through core.security.login_required, core.database.get_database and core.excel.to_xlsx. The core is not an inventory-specific framework. Copy app/ into an independent starter checkout to make an app of your own; replace the demonstration tests with tests for your app. Keep app.id stable once deployed and append new numbered migrations rather than rewriting the existing ones.

Build a demonstration archive from the original starter checkout using:

    sh build.sh --example inventory
    # or Windows PowerShell:
    .\build.ps1 --example inventory
    # or the underlying cross-platform command:
    python scripts/build_example.py

This builds the example in a fresh temporary source directory with the same core and native build pipeline. Windows produces a ZIP; Linux produces a tar.gz retaining executable permissions. No user data or credentials are bundled.

