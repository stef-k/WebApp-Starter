# Editable Word templates

A developer chooses the fields and adds a route once. A trusted author can
then change headings, letterheads, table designs and wording in Word. The
server reads the saved DOCX for each export. No Office installation, network
connection or restart is required on the server.

## Try the inventory example

1. In a development copy, append the following route to
   `examples/inventory/app/routes.py`. It reuses that file's imports,
   administrator and editor roles, search, ordering and 10,000-record limit.
   Set a smaller limit in your application if the report needs it. Each
   simultaneous download holds its document and serialized bytes in memory.
2. [Build the inventory example](../examples/inventory/README.md#developer),
   extract it and complete first-run setup in a separate test data directory.
   Leave the existing settings and credentials there.
3. Create `documents/` in that **data directory** (the absolute
   `--data-dir` if supplied). Copy
   [inventory.docx](../examples/inventory/inventory.docx) there as
   `documents/inventory.docx`. Nothing installs or seeds it automatically.
4. Sign in, add a few records and open `/export.docx`. Try
   `/export.docx?q=Office&sort=tag&direction=asc` to check a filtered report.
   The stock example has no Word route unless you add it.

```python
from core.word import WordExportError, download_document, render_docx

@routes.get("/export.docx")
@roles_required("admin", "editor")
def export_word():
    try:
        records = logic.export_records(*_search())
        rows = [
            {"tag": tag, "name": name, "location": location, "status": status}
            for tag, name, location, status in records
        ]
        document = render_docx("inventory.docx", {
            "title": "Inventory", "equipment": rows, "show_note": bool(rows),
        })
        return download_document(document, "inventory.docx")
    except logic.InvalidRecord as exc:
        abort(400, description=str(exc))
    except WordExportError:
        current_app.logger.exception("Inventory Word export failed")
        abort(500, description="Could not create the inventory report.")
```

## Edit the form in Word

Use one consistent font and style within each marker. Keep each placeholder
together in a single run of text. If a marker breaks, retype it in one go.
Apply formatting to the whole placeholder.

- The heading `{{ title }}` prints **Inventory**.
- Keep the first table row for column headings. Use a separate second row
  containing only `{%tr for item in equipment %}`.
- The third row is the pattern for each equipment record. Its four cells
  contain `{{ item.tag }}`, `{{ item.name }}`, `{{ item.location }}` and
  `{{ item.status }}`. An example row reads **00123**, Desk, Office, In use.
- The fourth row contains only `{%tr endfor %}`. Both control rows disappear.
  An empty result leaves the header.
- Below the table place `{%p if show_note %}` in its own paragraph, then
  the note, then `{%p endif %}` in another paragraph. The note appears
  only when at least one record matched.

Save a test copy as DOCX. Preview a report with no matches and one with
several rows. Check the header, page breaks and note. Preserve the previous
version before replacing the live file with the tested copy. Changes apply
to the next download.

## Application and deployment responsibilities

Templates can contain executable expressions. Only trusted authors may
supply or install them. Grant ordinary users no write access to this folder.
Keep it private, separate from uploads and public files. Include it in
[backup and restore](backups.md) even when the database is disabled.

In a Flask app context, `render_docx(filename, context)` returns a fresh
native document for [editing or download](development.md#word-documents).
Select a plain DOCX filename in code. Never use a request parameter. Provide
a dictionary with string keys, nested dictionaries, lists, strings, numbers
and booleans. Format amounts and dates before passing them. Use plain field
markers for literal text, including blank strings. Missing required fields,
invalid data, missing files and template errors raise `WordExportError`.
Keep the underlying exception in private diagnostics.
