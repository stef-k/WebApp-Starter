# WebApp-Starter

A small, reusable cross-platform Python web application starter built around Flask, Jinja and Waitress. Suitable for static websites, dynamic applications and internal line-of-business utilities, without requiring a separate database server, frontend framework, container runtime or installer.

**Status: V0 unit 1 implementation; native build qualification pending CI.** This is a new project, not a change to Phone Catalog.

### Unit 1 quick start

The bootstrap, default/static routes, application registration, editable TOML and native launch/build wrappers are implemented. Authentication, SQLite and Excel remain planned; trying to enable either unimplemented service fails clearly rather than pretending it is active.

**Developer prerequisites:** Python 3.12. Run from this checkout:

Linux:
```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-build.txt
sh run.sh
# separate terminal
sh build.sh
```

Windows (PowerShell):
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\run.cmd
# separate terminal
.\build.ps1
```

On first run, open the HTTP URL printed by the server (default http://127.0.0.1:5003/). The static homepage links to a dynamic Flask example at /about. Press Ctrl+C to stop the server. An app developer can register their own GET / in app/routes.py, replace the static index, or omit it and use the core welcome page.

The native executable and run launcher are in dist/webapp; portable archives are in release/ (Windows ZIP, Linux tar.gz). Extract and run the executable or native launcher; Python is not needed for a frozen package. CI builds each platform on its own OS. Linux builds are native x86-64 on the CI's Ubuntu 22.04 baseline; broader Linux distro/CPU compatibility is not claimed. A development-machine build inherits its native OS/architecture compatibility.

**Runtime settings:** the startup banner shows the persistent settings directory. Defaults are %LOCALAPPDATA%/webapp-starter on Windows and $XDG_DATA_HOME/webapp-starter (or ~/.local/share/webapp-starter) on Linux. For a deployment specify an absolute --data-dir path on each launch. Both launchers forward CLI arguments. The package's reference file is safe to copy, but only settings.toml in the data directory is active. The app creates settings.toml and regenerates settings.example.toml in that writable directory; it never writes to the program directory or automatically rewrites active settings.

For example, edit settings.toml and restart, without recompiling:

```toml
[server]
port = 5004
open_browser = true

[app]
name = "My Office App"

[app.settings]
about_text = "This text is controlled by configuration."
```

Visit /about to see the new behavior. app.id is chosen by developers in app/defaults.toml and determines the default data directory; it is not an administrator override. To validate configuration without starting the server or writing files, run the launcher or binary with --check-config. If settings.toml is accidentally deleted from an existing data directory, restore it from backup; the app stops safely rather than applying a new configuration.

Run source checks with `python -m pytest -q` in the activated environment. After building, `python tests/smoke_package.py` extracts and runs the native package from another working directory and verifies that changing TOML changes behavior after restart.

## Design principles

- Windows and Linux are first-class targets. Core application code is platform-neutral; launcher and packaging differences stay at the edges.
- Sane defaults, explicitly overridable by the application and administrator; no hidden registration order or runtime monkey-patching.
- Optional utilities are initialized only when needed. A static site needs neither SQLite nor login.
- The developer writes ordinary Flask routes, templates and business rules. The starter handles the repetitive infrastructure instead of inventing another web framework.
- Source and release packages contain no real data, local settings, passwords, database sidecars or session secrets.

## Proposed layout

    main.py                 # CLI and process entry point
    core/
      bootstrap.py          # Flask application factory and composition
      config.py             # Defaults, validation and path resolution
      defaults.toml         # Canonical core defaults, included in package
      server.py             # Waitress startup, shutdown and browser launch
      security.py           # Optional authentication and route protection
      database.py           # Optional SQLite connections, migrations, backup
      excel.py              # Optional safe XLSX export
      templates/            # Default layout/welcome/error views
    app/
      __init__.py           # App registration interface
      defaults.toml         # Application defaults and custom settings
      routes.py             # Application-owned routes
      logic.py              # Application-specific rules
      schema.sql            # Optional app-owned schema
      templates/
      static/               # Public assets only
    settings.example.toml   # Generated reference, safe to regenerate
    examples/               # Static site and unrelated inventory demonstration
    tests/
    scripts/                # Native Windows and Linux launch/build helpers
    .github/workflows/      # Cross-platform checks and packaging

The only integration point is the bootstrap/composition root, which loads the app explicitly. The app uses documented core utilities, but the core services do not import inventory or other business logic. Flask Blueprints are the normal route-registration mechanism; keep custom behavior in ordinary Python.

## Configuration and startup

Effective configuration is merged in order: core defaults → app defaults → administrator settings.toml. App-specific defaults and the canonical core defaults are bundled resources. Missing individual settings inherit defaults. Type-check known settings, report invalid combinations, preserve intentionally disabled features, and keep app-specific settings namespaced.

The generated settings.example.toml contains the complete documented defaults and can be recreated atomically if deleted; it is not the writable runtime configuration. A fresh install can initialize settings.toml as needed. Do not overwrite existing administrator settings; if active settings or a configured database are missing from an existing deployment, fail clearly instead of assuming a fresh installation. Explicit recovery only. No silent auto-reset of authentication, database paths or credentials.

Resolve bundled program resources separately from a stable, administrator-selectable writable data directory. Database, backups, settings, credentials and logs live outside public assets. Relative paths resolve consistently regardless of working directory. Loopback is the default binding; LAN binding is explicit. Never expose the persistent directory through static file serving.

Startup: parse CLI → load and validate settings/paths → initialize enabled services → register business routes and hooks → add missing defaults → validate route conflicts → start Waitress. Application factory can be tested independently of network startup.

## Default behavior

For GET /, prefer an explicit business route. If absent, serve the public static index.html if it exists. Otherwise use the built-in welcome page. Register the fallback only when no app root GET route has been declared; do not register competing handlers. Support ordinary public asset paths with safe file resolution; missing files return 404. App routes are explicit and custom templates take precedence over defaults. Detect conflicting routes and reserved authentication endpoints rather than silently replacing protections.

- Static site: no database or auth services; public HTML/CSS/JS.
- Dynamic site: normal Flask routes and templates; optional data utilities.
- LOB app: enable storage, auth and utilities behind explicitly chosen access rules. No schema-to-CRUD generator in V0; CRUD queries and validation belong to the app.

## Small utility set

- Authentication: salted password hashing through Werkzeug, local CLI --set-password with hidden repeated input, persistent random session secret, timeout, CSRF protection for state-changing requests, explicit login-required routes and safe logout. Defaults must not expose configured private records or exports. No custom wire hashing or encryption protocol. HTTP on a trusted LAN is explicitly unencrypted; document how an administrator may use a normal HTTPS reverse proxy. Treat sensitive deployments and credentials in transit as requiring TLS; never claim hashing replaces it.
- SQLite: parameterized queries, explicit connection lifetime, transactions, ordered schema versions and tested backups/restores. Keep SQLite on local disk, not a network share. Protect updates against stale writes where the app needs them. Migrations must fail safely and never recreate a missing configured database.
- Excel: export explicitly supplied columns and records, preserve values such as leading-zero identifiers, write untrusted strings as literal text rather than formulas. The app decides who can export and what data is included.
- Web helpers: shared layout, feedback/errors, form patterns, search, pagination. App-specific validation and queries remain in app code.
- Diagnostics: configuration check, basic health status and non-sensitive logging. Optional admin CLI --backup and --check-config; no mutation through diagnostics.

## V0 roadmap and acceptance

1. Platform-neutral bootstrap, startup, paths and regenerating TOML defaults. Static demo runs without storage or login; app-defined index wins; configuration and route conflicts fail clearly.
2. Optional auth and SQLite utilities with regression tests, then a small inventory app demonstrating create/read/update/delete, validation, search and safe Excel export without changing core.
3. Native launchers and reproducible release packaging for Windows and Linux, documented setup and service/autostart options, CI on both systems. Do not require Windows-specific modules in core.
4. Independent install/upgrade acceptance: use throwaway v1 inventory data, launch v2 from a different program directory against the same stable data directory, verify records/settings survive and restore a consistent backup to a separate test directory. Failure must not erase the existing database or permit incompatible versions to write it. A backup restore after new writes is not lossless rollback.

## Documentation to complete with implementation

Provide tested quick starts for both developers (create a new app from the template, use the registration API, override defaults, write routes and tests, package) and administrators (extract, run, first-run setup, configuration, LAN/HTTPS, paths, backups, upgrades and recovery). Include complete static and inventory examples. Document actual tested commands and supported OS versions rather than promising untested support. No production-ready claim until acceptance passes.

