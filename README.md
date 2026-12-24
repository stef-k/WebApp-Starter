# WebApp-Starter

Build a local website or small office application with Python, Flask and SQLite.
One computer runs the app. People open it in a browser. Native packages include
the runtime, Bootstrap styles, editor and export libraries. No database server,
frontend build tools or Office installation are required on the host.

## Run a package

Choose the **starter** for a public demonstration or **inventory** for a working
equipment catalog. Use an archive matching your host from the application's
release page. For WebApp-Starter, see [Releases](https://github.com/stef-k/WebApp-Starter/releases). Supported builds target Windows x86-64, Linux x86-64 and Linux ARM64.

1. Extract the whole archive into a new program folder.
2. Open a terminal there. Run `.\run.cmd` on Windows or `./run.sh` on Linux.
   Inventory asks you to choose its first administrator password in the terminal.
3. Visit the printed address, normally `http://127.0.0.1:5003/`. Stop with Ctrl+C.

The default address is local to this computer. Before sharing an installation,
choose a stable data folder and access policy. The [operating guide](docs/running.md)
covers configuration, backups and upgrades. It ships with the starter.
Edit only the active `settings.toml` in the printed data folder.
The commented `settings.example.toml` is a reference.

## Create an application

Start in the original [source folder](https://github.com/stef-k/WebApp-Starter) with Python 3.12. Choose an unused
destination outside the starter. On Linux use `python3` if needed.

```sh
python create.py ../OfficeOrders
cd ../OfficeOrders
```

Creating the folder works offline. Installing development dependencies
requires access to the packages once. If you already have a generated project,
start with [setup and native builds](docs/development.md#develop-and-build-from-source).
Put your routes, templates, migration files and defaults under `app/`.

## Choose a guide

The following guides and examples are included in the source distribution.

- [Examples by task](docs/examples.md) from a static site to scoped editing.
- [Accounts and permissions](docs/access.md) for private sites and office teams.
- [Private files](docs/uploads.md), [rich text](docs/richtext.md) and
  [Word templates](docs/word-templates.md) for reporting.
- [All guides](docs/index.md) including deployment, exports and recovery.
