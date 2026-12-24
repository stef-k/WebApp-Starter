# Rich text in application forms

Use these helpers only for fields that accept formatted content. Ordinary
Jinja values and account notes keep their usual escaping. The packaged
server includes the HTML sanitizer and requires no network connection.

## Opt in to offline editing

Add `data-rich-editor` to an editable textarea on a page extending
`base.html`. Use a separate label and unique ID per field. For a custom
layout include the starter styles and the same module script as the base
template. Unmarked fields stay plain. No frontend tools, network access or
new settings are required to develop or package an app.

For a working preview, append this route to `examples/inventory/app/routes.py`
and create `examples/inventory/app/templates/report_preview.html` with
the second block. [Build the inventory example](../examples/inventory/README.md#developer),
sign in and visit `/report-preview`. The example validates on the server
and shows the result without saving a business record.

```python
from core.richtext import RichTextError, image_ids, sanitize_html

@routes.route("/report-preview", methods=["GET", "POST"])
@roles_required("admin", "editor")
def report_preview():
    title = request.form.get("title", "").strip()
    description = ""
    error = None
    if request.method == "POST":
        try:
            description = sanitize_html(request.form["description"])
            if image_ids(description):
                raise RichTextError("New reports cannot contain images.")
            if not title:
                error = "Enter a title to preview the report."
        except RichTextError as exc:
            description = ""
            error = str(exc)
    return render_template("report_preview.html", title=title, description=description,
                           error=error, cancel="/", submit="Preview"), 400 if error else 200
```

```html
{% extends "starter_form.html" %}
{% block title %}Report preview{% endblock %}
{% block fields %}
  <label for="title">Report title</label>
  <input id="title" class="form-control" name="title" value="{{ title }}">
  <label for="description">Description</label>
  <textarea id="description" name="description" data-rich-editor>{{ description }}</textarea>
  {% if title and not error %}
    <article><h2>{{ title }}</h2><div class="richtext">{{ description|richtext }}</div></article>
  {% endif %}
{% endblock %}
```

Type a paragraph, select text to format it and use **Link** to enter a web
address or local path. Leave the address blank to remove a link. **Table**
creates a two-column table with a header. Place the cursor in a cell to
change rows or columns. Tab through the controls and press Enter or Space
to activate a button. Try submitting without a title, then correct it and
check that the formatting survives. Pasting uses supported HTML formatting
from Word. Font choices, colors and images are discarded.

This text-only preview does not upload files. Existing local references appear as
placeholders. Use Undo if an edit removes one. Refuse changes to existing
image IDs on the server as shown below. If the editor cannot start, the
original HTML remains in the field with an error message.

## Add images to an equipment report

This optional example stores one rich report on each equipment record.
It uses the [private upload service](uploads.md). The stock inventory app
has no report routes or extra migrations. Work in a development copy with
a separate test data directory.

1. In `examples/inventory/app/defaults.toml`, add `uploads = true` to the
   existing `[features]` table. Keep authentication and the database enabled.
   Add `equipment = "Equipment files"` under `[app.scopes]`, creating that
   table if necessary. Administrators have access. Assign the scope to
   editors who need it.
2. Copy the following files from [the image example](../examples/inventory/images/)
   into `examples/inventory/app/` using the destinations below.

   | Source | Destination |
   | --- | --- |
   | [0002_reports.sql](../examples/inventory/images/0002_reports.sql) | `migrations/0002_reports.sql` |
   | [reports.py](../examples/inventory/images/reports.py) | `reports.py` |
   | [report.html](../examples/inventory/images/report.html) | `templates/report.html` |

3. Append `from . import reports` to the **end** of the inventory app's
   `routes.py`, after the blueprint is defined. [Build and launch inventory](../examples/inventory/README.md#developer).
   Use the next available migration number if your app already has a second migration.
4. Sign in, create the first item and visit `/items/1/report`. Substitute
   the actual item ID for an existing record. Use **Insert image**, paste
   an image file or drop it into the editor. Select it to change the width,
   alignment or alternative text. Choose **Save** and reopen the report to
   check the saved view. **Cancel** leaves the record unchanged.
5. Try [Word exports](word-templates.md#formatted-reports-and-photographs) with the saved report.

### How to integrate another form

Keep the normal CSRF field and `data-rich-editor`. Only provide these three
attributes for an authorized field with uploads enabled. Use the template
above to see how to escape each value. Custom layouts must also put
`data-uploads-enabled` on the root HTML element only when the feature is on.

- `data-image-upload` is the app's root-relative POST endpoint. The editor
  sends a multipart `file` and `draft` plus the `X-CSRF-Token` header.
  Return JSON with an opaque `id` and a temporary local `url`, or a non-2xx
  response with a short `error` message. Only JPEG, PNG and WebP files qualify.
- `data-image-draft` holds a server-issued ticket. The example binds it
  to the session, item and revision for 24 hours. Every upload and pending
  preview checks this ticket. Restrict access to server logs that may
  contain preview query strings.
- `data-image-previews` is a JSON object mapping authorized IDs to local
  preview URLs. Check permission again when delivering each image.
  Supply only saved images for this record and pending ones in this draft.
  Keep URLs and tickets out of stored HTML.

Wait for uploads to finish or use **Retry** or **Remove** on a failed upload.
If a draft expires, replace pending images before saving again. If someone
else saved the record, copy your edits before reloading. The report write
and claims for retained images share one transaction. Abandoned files
expire through [automatic cleanup](uploads.md#cleanup-and-recovery).

Removing a saved image detaches it from the report. The example keeps the
committed file and stops serving it through the report. Decide when your app
should delete retained files, including on record deletion. Use the
[transactional deletion example](uploads.md#handle-record-deletion) with
owner type `report` and the equipment ID. Back up the database and
[matching uploads](backups.md#attachment-backups) together.

## Save and reopen

Call this function inside an authorized, CSRF-protected form handler after
checking access to the record. With uploads unavailable, reject changes to
the saved local image references. For a new record, pass an empty previous
value. Use the same transaction or revision check as the record update.

```python
from core.richtext import RichTextError, editor_html, image_ids, sanitize_html

def prepare_description(submitted, previous):
    clean = sanitize_html(submitted)
    if image_ids(clean) != image_ids(editor_html(previous)):
        raise RichTextError("Keep the existing images while uploads are disabled.")
    return clean
```

For example, in a Flask view with an app-owned `record` and `save_description`
function, run the business write only after all fields have passed validation.

```python
try:
    description = editor_html(record.description)
except RichTextError as exc:
    abort(400, description=str(exc))  # Keep the original value for repair.

if request.method == "POST":
    try:
        description = prepare_description(request.form["description"], record.description)
    except RichTextError as exc:
        return render_template("edit.html", description=description, error=str(exc)), 400
    # Check any business requirements, including whether this field is required.
    save_description(record, description)

return render_template("edit.html", description=description)
```

Use normal escaping inside the textarea. On a business validation error,
redisplay the sanitized submission. If sanitation itself fails, explain the
failure and retain the prior safe value. Never mark the textarea content safe.

```html
<label for="description">Description</label>
<textarea id="description" name="description" data-rich-editor>{{ description }}</textarea>
{% if error %}<p role="alert">{{ error }}</p>{% endif %}
```

## Display in an HTML body

```html
<div class="richtext">{{ record.description | richtext }}</div>
```

The filter checks stored content again without updating the record. Missing or
oversized fields display as empty. Unsupported images become escaped alt text
on display and reopening. Use this filter only in an HTML body. Keep it out
of attributes, scripts and textareas.

For a quick package check, add this route to the inventory example before
building and visit `/formatted` after signing in.

```python
from flask import render_template_string
from core.richtext import sanitize_html

@routes.get("/formatted")
@roles_required("admin", "editor")
def formatted():
    text = sanitize_html('<p style="color:red"><b>Έλεγχος</b></p>')
    return render_template_string('<div class="richtext">{{ text|richtext }}</div>', text=text)
```

## Supported content and limits

- The editor keeps oversize edits available for correction. The server checks
  each field against 256 KiB of UTF-8 before and after sanitation,
  5,000 elements and 32 nesting levels. Normal Flask request limits still
  apply. Violations raise `RichTextError`.
- Use `p br h1` through `h6`, `strong em u s`, `blockquote`, nested `ol ul li`
  with a positive ordered list start, and `table thead tbody tfoot tr th td`.
  Use `data-align` on headings and paragraphs with `left center right justify`.
  Fonts, colors, arbitrary styles, scripts and handlers are removed.
- Links may point to HTTP, HTTPS or an app path beginning with one slash.
  Unsupported destinations lose the link target and retain their text.
- An image stores only a lowercase UUID4 hex reference, optional alt text,
  width of 1–4096 pixels and optional `left center right` alignment.
  For example, `<img data-upload-id="21a2d8abf4194e3ba8ff7000072fdec2" width="320" alt="Motor">`.
  Submissions with image URLs or embedded data are rejected.

## Authorized image display

`image_ids(clean_html)` returns a list of distinct IDs in first appearance
order. A valid ID grants no access. When adding upload support, compare every
ID with the authorized draft or saved record before committing changes.
Keep image insertion disabled when uploads are off and omit the callback.

```html
<div class="richtext">{{ record.description | richtext(image_url=authorized_image_url) }}</div>
```

Bind the callback to the current viewer and record. Given one ID, return a
protected root-relative URL for a permitted image or `None` if unavailable.
Recheck permission in the image delivery route. The filter never fetches a
URL. Preview addresses and draft credentials do not belong in saved HTML.

## Refresh the editor distribution

Only starter maintainers need Node.js and npm for this step. The starter
repository contains `scripts/editor/` with pinned Tiptap 3.35.3, esbuild
0.28.2 and a lockfile. A generated app receives the ready-to-use files
under `core/ui/`. Keep `tiptap-LICENSES.txt` beside `tiptap.min.js` when
redistributing. It contains the notices for Tiptap, ProseMirror and other
bundled libraries.

The base page loads a roughly 0.6 KB detector. The first marked field loads
another 464 KB of uncompressed JavaScript shared by all fields on the page.
The scripts and notices add about 148 KB compressed.

From a starter checkout, update the exact Tiptap versions together and
refresh the lockfile with `npm install --ignore-scripts` when changing pins.
To reproduce the checked-in assets with the current lockfile, run these commands.

```sh
cd scripts/editor
npm ci --ignore-scripts
node build.mjs
```

Review the generated module and notices. Build both native apps, run the
packaged smoke checks and repeat the preview above offline in light and
dark themes at phone and desktop widths. Check pasted formatting, table
edits, keyboard focus, validation and reopening with image placeholders.
