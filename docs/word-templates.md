# Editable Word templates

<!-- {% raw %} -->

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
2. [Build the inventory example](development.md#an-independent-example-equipment-inventory),
   extract it and complete first-run setup in a separate test data directory.
   Leave the existing settings and credentials there.
3. Create `documents/` in that **data directory** (the absolute
   `--data-dir` if supplied). Copy
   [the sample file](https://github.com/stef-k/WebApp-Starter/blob/main/examples/inventory/inventory.docx)
   from `examples/inventory/inventory.docx` there as
   `documents/inventory.docx`. Nothing installs or seeds it automatically.
4. Sign in, add a few records and open `/export.docx`. Try
   `/export.docx?q=Office&sort=tag&direction=asc` to check a filtered report.
   The stock example has no Word route unless you add it.

```python
from flask import current_app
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
markers for literal text, including blank strings. Each CRLF pair, lone CR
or LF produces one line break. Characters forbidden in XML, including NUL,
raise `WordExportError` before download. Missing required fields,
invalid data, missing files and template errors raise `WordExportError`.
Keep the underlying exception in private diagnostics.

## Formatted reports and photographs

Follow [Add images to an equipment report](richtext.md#add-images-to-an-equipment-report)
and save a report with a numbered list, a table and a photograph. Choose
**Download saved report (Word)** to export the saved version immediately.
Unsaved edits stay in the browser.

For a staff-designed layout, create `documents/report.docx` beside the
inventory template. Start with a blank DOCX or save a separate copy of
`inventory.docx` and replace its body. Add a header and type these three
paragraphs, pressing Enter after each of the first two.

```text
Equipment {{ tag }}
{{p findings }}
Signature ____________________
```

If filling the report fails, check for `{{ findings }}` in place of
`{{p findings }}`. A regular text field cannot hold rich paragraphs or tables.
Keep the rich marker alone in a body paragraph, with consistent formatting
throughout the marker. Visit `/items/1/report-template.docx` while signed in,
using the saved item's ID. The header and signature stay in place. Empty
findings remove the marker paragraph. Ordinary fields such as `tag` always
display literal text.

### Use in another app

After authorizing the viewer and loading the saved record, choose either
path below. Both return control to your route for further edits and
`download_document`. The `examples/inventory/images/reports.py`
shows the role, scope and attachment checks.

```python
from core.word import add_richtext, create_document, render_docx, richtext_to_docx

# Append to a native document in place.
document = create_document()
add_richtext(document, html, resolve_image=resolve_image)

# Or defer conversion until the chosen template is loaded.
formatted = render_docx("report.docx", {
    "tag": tag,
    "findings": richtext_to_docx(html, resolve_image=resolve_image),
})
```

Pass saved HTML directly. Both paths apply the [fixed editor policy](richtext.md#supported-content-and-limits).
For text-only content omit `resolve_image`. Otherwise the callback receives
an upload ID. Check that the committed image belongs to this record and
that the current viewer may read it, then return `core.uploads.read_image(uid)`
or return `None` to deny access. Never resolve a URL or filesystem path.
Missing, denied or invalid images and conversion errors raise
`WordExportError`. Discard the unfinished document and show a generic
error before starting a download. Display fallback text cannot replace a
required image.

- Headings, paragraphs, breaks, alignment, quotes, combined bold, italic,
  underline and strike marks, and approved hyperlinks carry over. Existing
  Word styles determine the appearance. Decorative CSS is ignored.
- Nested lists use indented text labels to preserve order and restarts.
  Editing the list in Word requires updating the labels manually.
- Basic tables preserve cell text including leading zeros. Short rows gain
  empty cells. A table exceeding 5,000 cells after padding fails export.
- Pictures occupy separate paragraphs to keep alignment local. Widths use
  96 pixels per inch and shrink to fit the available width. WebP and
  incompatible JPEGs convert in memory. Phone photos use their saved
  display orientation. The DOCX embeds the pictures, so
  offline viewing leaves the original files untouched.

<!-- {% endraw %} -->
