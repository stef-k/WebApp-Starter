# WebApp-Starter guides

Run a single app on your computer or serve several people from one office host.
Start with the [package quick start](running.md#quick-start-for-users-and-administrators)
or [create your own application](development.md). Use the source revision
that matches your package for scripts and examples.

[Source and sample files](https://github.com/stef-k/WebApp-Starter) ·
[Release downloads](https://github.com/stef-k/WebApp-Starter/releases) · [Changelog](changelog.md)

WebApp-Starter uses Python, Flask and optional SQLite storage. Native packages
include the runtime, Bootstrap assets, rich text editor and export libraries.
The host can run offline without a separate database server, frontend build
tools or Microsoft Office. Choose source to change business rules, add pages
or build an executable of your own.

**Learning by example?** Follow the [worked examples](examples.md) from a static site to separate office teams. For settings, see [which file to edit](configuration.md).

## Run a local or office installation

| Task | Guide |
| --- | --- |
| Choose anonymous, shared-password or named access | [Authentication](running.md#optional-authentication) |
| Try a working equipment catalog | [Inventory walkthrough](examples.md#one-administrator-and-read-only-visitors) |
| Open a browser on desktop runs only | [Launch options](running.md#choose-whether-to-open-a-browser) |
| Ask before creating an empty database | [First startup and recovery](running.md#confirm-database-creation) |
| Start automatically with Windows Task Scheduler or systemd | [Deployment](deployment.md) |
| Serve a private LAN over HTTPS | [Optional host proxy](https.md) |
| Schedule snapshots and test recovery | [Backups](backups.md) |
| Look up error references or capture startup output | [Diagnostics](diagnostics.md) |
| Replace an executable and retain data | [Upgrade checklist](running.md#upgrade-without-moving-data) |

## Develop an application

- [Developer helper reference](helpers.md) lists Python imports, Jinja components and browser helpers.
- [Build, test and package](development.md) covers project identity, configuration and source layout.
- [Release a generated project](development.md#optional-releases-for-generated-projects) covers optional manual releases on GitHub.
- [Account fields and permissions](access.md) covers roles, scope assignments and record checks.
- [Presentation](presentation.md) covers local Bootstrap assets, templates, navigation, themes and [UI languages](presentation.md#change-the-language-of-the-shared-ui).
- [Alerts, dialogs and prompts](feedback.md) covers inline alerts, Flask flash messages, modal forms and [recovering input after validation errors](feedback.md#correct-a-rejected-submission).
- [Interactive forms and tables](helpers.md#browser-helpers) covers confirmation, repeated submissions and instant filtering.
- [Error handling](presentation.md#recover-when-the-error-page-breaks) shows the fallback page and how to [report a handled failure](helpers.md#report-a-failure).
- [Private attachments](uploads.md) covers local uploads, record ownership and automatic cleanup.
- [Rich text](richtext.md) covers the offline editor, storage, [equipment reports with photos](richtext.md#add-images-to-an-equipment-report) and HTML display.
- [Database transactions](development.md#database-transactions) and [audit history](audit-history.md) show how to keep related writes together.
- [Detect stale changes](development.md#detect-stale-edits-and-deletes) shows how two editors can share a table without adding a revision column.
- [Word](development.md#word-documents), [Excel](development.md#excel-utility) and [CSV](development.md#csv-utility) cover download handlers and data limits.
- [Complete Excel downloads](helpers.md#complete-excel-downloads) shows how to split a large report into numbered workbooks.
- [Editable Word templates](word-templates.md) include an inventory form and placement guide.
