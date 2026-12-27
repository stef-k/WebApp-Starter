# WebApp-Starter

**Build a local website or small office app with Python, Flask and SQLite.**
One computer runs the app. Everyone uses a browser.

Native packages run offline and include Python and all dependencies.
The host needs no database server, frontend tools or Microsoft Office.

[Try a download](https://github.com/stef-k/WebApp-Starter/releases) · [Create an app](#create-an-application) · [Browse the guides](docs/index.md) · [Changelog](docs/changelog.md)

## What you can build

Write your routes, business rules and views in `app/`. Choose the features you need.

| Area | Included |
| --- | --- |
| Interface | Responsive Bootstrap layouts, themes, [UI languages, instant search and form controls](docs/presentation.md), [alerts, dialogs and prompts](docs/feedback.md) |
| Access | Public pages, one administrator or named accounts with roles and scope assignments |
| Data | Local SQLite storage, migrations, backups and private attachments |
| Support | [Private rotating logs](docs/diagnostics.md) with error references |
| Reports | Rich text with local images, editable Word templates, [Excel downloads](docs/helpers.md#complete-excel-downloads) and CSV exports |

| Inventory example | Optional report editor |
| --- | --- |
| ![Equipment list with search, sorting and export controls](docs/inventory.png) | ![Dark theme showing formatted inspection notes and a Word download](docs/report.png) |

## Run a package

Choose **inventory-example** for a working catalog or **webapp-starter**
for a public demo. Downloads support Windows x86-64, Linux x86-64 and Linux ARM64.

1. Extract the archive and run `.\run.cmd` on Windows or `./run.sh` on Linux.
   Inventory prompts for an administrator password.
2. Open the printed address, usually `http://127.0.0.1:5003/`. Press Ctrl+C to stop.

Access starts on this computer only. See the [operating guide](docs/running.md)
before sharing over a network.

## Create an application

In the original source folder, create a new project offline with Python 3.12.

```sh
python create.py ../OfficeOrders
cd ../OfficeOrders
```

Next, [install dependencies and build your executable](docs/development.md#develop-and-build-from-source).
See the [helper reference](docs/helpers.md) for Python, Jinja and JavaScript examples.

## Which configuration file should I edit?

**Running an app?** Edit `settings.toml` in the data folder printed at startup
and restart. **Building an app?** Set defaults in `app/defaults.toml`.

<details>
<summary>All five files and their loading order</summary>

| File | Purpose |
| --- | --- |
| `core/defaults.toml` | Framework defaults |
| `app/defaults.toml` | Application defaults |
| `settings.toml` | Overrides for this installation |
| `app/settings-help.toml` | Descriptions of custom settings |
| `settings.example.toml` | Generated reference with accepted values |

Only the first three supply values, in the order shown. Later files override
individual keys. See the [configuration guide](docs/configuration.md) for examples.

</details>

## Examples and documentation

[Worked examples](docs/examples.md) cover static sites through scoped permissions.
Add the [report editor](docs/richtext.md#add-images-to-an-equipment-report)
and [Word exports](docs/word-templates.md#formatted-reports-and-photographs)
to inventory using the source guides.

## License

WebApp-Starter uses the [MIT License](LICENSE). Generated projects and native
packages include a copy. Bundled third-party components retain their own licenses.
