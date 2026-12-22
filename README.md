# WebApp-Starter

A small, reusable cross-platform Python web application starter built around Flask, Jinja and Waitress. Suitable for static websites, dynamic applications and internal line-of-business utilities, without requiring a separate database server, frontend framework, container runtime or installer.

**Status: V0 design agreed; implementation and release qualification are pending.** This is a new project, not a change to Phone Catalog.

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
