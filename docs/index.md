# WebApp-Starter guides

Start with the [package quick start](../README.md#quick-start-for-users-and-administrators)
or [create your own application](development.md). Use the source revision
that matches your package for scripts and examples.

## Run a local or office installation

| Task | Guide |
| --- | --- |
| Choose anonymous, shared-password or named access | [Authentication](../README.md#optional-authentication) |
| Try a working equipment catalog | [Inventory manual](../examples/inventory/README.md) |
| Start automatically with Windows Task Scheduler or systemd | [Deployment](deployment.md) |
| Serve a private LAN over HTTPS | [Optional host proxy](https.md) |
| Schedule snapshots and test recovery | [Backups](backups.md) |
| Capture bounded startup output | [Diagnostics](diagnostics.md) |
| Replace an executable and retain data | [Upgrade checklist](../README.md#upgrade-without-moving-data) |

## Develop an application

- [Build, test and package](development.md) covers project identity, configuration and source layout.
- [Release a generated project](development.md#optional-releases-for-generated-projects) covers optional manual releases on GitHub.
- [Account fields and permissions](access.md) covers roles, scope assignments and record checks.
- [Presentation](presentation.md) covers local Bootstrap assets, templates, navigation and themes.
- [Private attachments](uploads.md) covers local uploads, record ownership and automatic cleanup.
- [Rich text](richtext.md) covers the offline editor, storage, [equipment reports with photos](richtext.md#add-images-to-an-equipment-report) and HTML display.
- [Database transactions](development.md#database-transactions) and [audit history](audit-history.md) show how to keep related writes together.
- [Word](development.md#word-documents), [Excel](development.md#excel-utility) and [CSV](development.md#csv-utility) cover download handlers and data limits.
- [Editable Word templates](word-templates.md) include an inventory form and placement guide.

## Maintain the starter

See the [release process](development.md#maintainer-release-process),
[feature admission criteria](feature-admission.md) and
[original admission decisions](admission-v0.2.1.md).
