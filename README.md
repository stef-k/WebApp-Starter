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

## Which configuration file should I edit?

| I want to… | File | What to do |
| --- | --- | --- |
| Configure one installation | **`settings.toml`** in the data folder printed at startup | Edit only the keys you need and restart. |
| Set defaults for my application | **`app/defaults.toml`** | Edit in source and rebuild for distribution. |
| Describe custom settings | `app/settings-help.toml` | Add descriptions for the generated reference. |
| Look up available settings | `settings.example.toml` | Read the comments and copy selected keys with their section headings. |
| Maintain the framework | `core/defaults.toml` | Set the baseline for all applications. |

Settings load in this order, with later files overriding individual keys.

`core/defaults.toml` → `app/defaults.toml` → `settings.toml`

The help and reference files supply no runtime values. See the
[configuration guide](docs/configuration.md) for examples and exceptions.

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
