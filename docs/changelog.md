# WebApp-Starter changelog

These changes apply to the starter and its examples. Projects made with
`create.py` keep their own copy of the framework. Downloading a newer starter
does not update an existing project.

## 1.2.0 — 2026-12-27

**Before upgrading**, check any flash messages that contain HTML. The shared
layout now displays tags as plain text even when the message is marked safe.
Keep formatting in your template.

- [Return to a rejected dialog](feedback.md#correct-a-rejected-submission)
  with a focused error summary and the values supplied by the handler.
- [Show messages and collect input](feedback.md#show-messages-and-collect-input)
  with Bootstrap dialogs that also work as inline content without scripts.
- [Show inline alerts and Flask flashes](feedback.md) with optional manual or
  timed dismissal.

## 1.1.0 — 2026-12-27

### Before upgrading

- Back up your data and settings. Follow the [upgrade checklist](running.md#upgrade-without-moving-data)
  for a packaged app. Keep the application ID and data folder unchanged.
- `--non-interactive` now suppresses browser launch even if the configuration
  enables it. Use [`--open-browser` or `--no-browser`](running.md#choose-whether-to-open-a-browser)
  for individual desktop launches.
- New generated projects enable [private rotating logs](configuration.md#application-diagnostics).
  Existing apps without a logging setting, the base demo and inventory keep
  logging off. When enabled, look up [error references](diagnostics.md) in
  the data folder.
- [Database creation approval](running.md#confirm-database-creation) is optional
  and off by default. If enabled, authorize a new database locally before
  scheduling unattended starts.

### Building an application

- [Translate the shared UI](presentation.md#change-the-language-of-the-shared-ui)
  with a bundled language file. English remains the default. The source includes
  a Greek example.
- [Confirm an action](presentation.md#confirm-a-post-with-one-shared-dialog)
  with one Bootstrap dialog and [prevent repeated submissions](presentation.md#prevent-repeated-submissions)
  while a form is saving.
- [Filter a full table or grid](presentation.md#filter-a-fully-loaded-table)
  in the browser, with optional custom matching.
- Use [record snapshots](development.md#detect-stale-edits-and-deletes) to
  detect conflicting edits and deletes without adding a revision column.
- [Download complete Excel reports](helpers.md#complete-excel-downloads) as one
  workbook or a ZIP of numbered workbooks above 10,000 rows. The single-workbook
  helper retains its limit.
- A [standalone error page](presentation.md#recover-when-the-error-page-breaks)
  preserves the HTTP status when the usual error template fails.

### Fixes

- Interrupted setup releases the listener. Password cancellation gives retry
  guidance. Account configuration checks leave SQLite recovery files untouched.
- Excel exports retain trailing blank records and reject worksheet titles
  with outer apostrophes or more than 31 UTF-16 units.

## 1.0.0 — 2026-12-24

[First stable release](https://github.com/stef-k/WebApp-Starter/releases/tag/v1.0.0)
with offline starter and inventory packages for Windows x64, Linux x64 and
Linux ARM64.
