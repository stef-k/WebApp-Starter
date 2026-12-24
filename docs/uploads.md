# Attach private files to records

<!-- {% raw %} -->

Uploads are off by default. Enable `database`, `authentication` and `uploads`
in the existing `[features]` section of your app and restart. Use a private
data directory writable only by the server account. The application chooses
the routes and enforces [roles, scopes and record access](access.md).
The starter exposes no public file directory or upload endpoint.

## Try it in the inventory example

In a development copy, edit `examples/inventory/app/defaults.toml`. Add
`uploads = true` under the existing `[features]` and append this table.

```toml
[app.scopes]
# Nonblank scope label. Keep the key stable.
equipment = "Equipment files"
```

Append the following to `examples/inventory/app/routes.py`. The app uses
one scope for all equipment. Administrators have it automatically. Assign it
to editors who should manage attachments. In an app with row-level rules,
check the actual record on every operation, including inside the save
transaction. An upload ID alone grants no permission.

```python
import secrets

from core.database import get_database
from core.security import scopes_required
from core.uploads import (
    UploadError, commit_upload, download_upload, get_attachments, get_upload, save_upload,
)


@routes.errorhandler(UploadError)
def upload_error(exc):
    messages = {
        400: "Choose a supported file.",
        404: "Attachment unavailable.",
        409: "Reload the record and upload the file again.",
        413: str(exc),  # The intake error includes the configured file limit.
    }
    return messages.get(exc.status, "Attachment storage unavailable."), exc.status


def equipment(item_id):
    if not current_app.config["STARTER_SETTINGS"]["features"]["uploads"]:
        abort(404)
    try:
        return logic.get_record(item_id)
    except logic.MissingRecord:
        abort(404)


@routes.route("/items/<int:item_id>/files", methods=["GET", "POST"])
@roles_required("admin", "editor")
@scopes_required("equipment")
def attachments(item_id):
    item = equipment(item_id)
    if request.method == "GET":
        return render_template("attachments.html", item=item,
                               files=get_attachments("equipment", item_id))

    revision = request.form.get("revision", type=int)
    if revision != item["revision"]:
        abort(409, description="Reload the record and select your files again.")
    files = request.files.getlist("files")
    if not files or any(not f.filename for f in files):
        abort(400, description="Select at least one file.")

    # Stage outside the business write. The browser never supplies a draft ID.
    draft = secrets.token_urlsafe(32)
    pending = [save_upload(f, draft=draft) for f in files]
    with get_database().write() as conn:
        changed = conn.execute(
            "UPDATE equipment SET revision=revision+1 WHERE id=? AND revision=?",
            (item_id, revision),
        )
        if changed.rowcount != 1:
            abort(409, description="Reload the record and select your files again.")
        for file in pending:
            commit_upload(conn, file.id, draft=draft, entity_type="equipment", entity_id=item_id)
    return redirect(url_for("inventory.attachments", item_id=item_id))


@routes.get("/items/<int:item_id>/files/<upload_id>")
@roles_required("admin", "editor")
@scopes_required("equipment")
def attachment(item_id, upload_id):
    equipment(item_id)
    file = get_upload(upload_id)
    if not file or (file.entity_type, file.entity_id) != ("equipment", str(item_id)):
        abort(404)
    return download_upload(file.id)
```

Create `examples/inventory/app/templates/attachments.html` with this form.

```html
{% extends "base.html" %}
{% block content %}
  <h1>Attachments for {{ item.tag }}</h1>
  <ul>
    {% for file in files %}
      <li><a href="{{ url_for('inventory.attachment', item_id=item.id, upload_id=file.id) }}">{{ file.name }}</a>
          ({{ file.size }} bytes)</li>
    {% endfor %}
  </ul>
  <form method="post" enctype="multipart/form-data">
    <input type="hidden" name="_csrf" value="{{ csrf_token() }}">
    <input type="hidden" name="revision" value="{{ item.revision }}">
    <label for="files">Add attachments</label>
    <input class="form-control mb-3" id="files" type="file" name="files" multiple required>
    <button class="btn btn-primary" type="submit">Save files</button>
  </form>
{% endblock %}
```

### Handle record deletion

In `examples/inventory/app/logic.py`, inside `delete_record`, immediately
after the successful revision-checked delete and **still inside** the write
transaction, add this block. Only the inventory administrator can delete a
record. If your app limits deletion by scope, enforce it here too. This
example refuses a record deletion with attachments while uploads are off.

```python
        from core.uploads import delete_upload

        if conn.execute("SELECT 1 FROM sqlite_master WHERE name='starter_uploads'").fetchone():
            files = conn.execute(
                "SELECT id FROM starter_uploads WHERE entity_type=? AND entity_id=?",
                ("equipment", str(item_id)),
            ).fetchall()
            for file in files:
                delete_upload(conn, file["id"])
```

[Build and start the inventory app](development.md#an-independent-example-equipment-inventory)
with a fresh data directory. Sign in, add a record and open `/items/1/files`
for the first item. Select two files, save and download them. Increasing the
record revision prevents another open form from silently overwriting changes.
If any file fails, the whole record update rolls back. Staged files expire.

## Per-file limit

In the active data directory, set the following in `settings.toml` and restart.
Omitting the setting uses the default shown here. No rebuild is needed.

```toml
[uploads]
# Whole MiB per new file, from 1 to 100.
max_file_size_mb = 25
```

Use an integer from 1 to 100. One MiB is 1,048,576 bytes. Each file is
checked independently. The server accepts a valid file exactly at the limit
and rejects a larger one with HTTP 413 in the example. Reducing the limit
leaves existing attachments and their backups available. The image pixel
limit stays the same.

Each simultaneous upload can hold a full file in memory during validation.
On smaller hosts consider a lower value. Size the [proxy request limit](https.md#upload-request-size)
for the combined files, other fields and multipart overhead.

## Storage and delivery

- Pass a Flask file from `request.files` to `save_upload(file, draft=draft)`.
  Supported formats include JPEG (`.jpeg`, `.jpg`), PNG or WebP
  single still images up to 25 million pixels, PDF, DOCX, XLSX or UTF-8 CSV.
  Native builds omit Pillow’s unused AVIF plugin to keep archives small.
  If custom app code independently needs AVIF, remove the
  `PIL.AvifImagePlugin` exclusion in `scripts/build.py` and rebuild.
  The server decodes the image, checks PDF headers and cross-reference
  offsets, and checks Office package structure without extracting files.
  For Office files the manifest and root relationships are limited to
  1 MiB each and the main XML part to 64 MiB uncompressed. CSV must
  contain UTF-8 text without binary control characters.
  Format checks do not certify a file free
  of malware. Apply narrower business limits and an overall request limit
  appropriate to the number of files you expect.
- The result has `id`, `name`, `mime`, `size`, `state`, `entity_type` and
  `entity_id`, plus `uploader` (username) and `created_at` (UTC Unix seconds).
  The filename is for display. Storage uses generated names
  under the private `uploads/` directory, separate from trusted `documents/`.
  Reserve `starter_uploads` and `starter_upload_deletions` for the framework.
  Startup prepares them before numbered app migrations when uploads are on.
- For separate preview requests, issue a random draft on the server and
  bind it to the authorized record and session. Verify that binding on every
  request. Use `get_upload(id, draft=draft)` and
  `download_upload(id, draft=draft, inline=True)` for a pending image.
  Pending files require the matching signed-in session and draft. A hidden
  field alone cannot establish ownership. Committed files require a fresh
  record permission check. `get_upload` returns `None` if unavailable.
- Use `get_attachments(type, id)` for the committed list in creation order.
  Stable record IDs may be strings or integers. Integers become decimal text.
  Downloads use attachment disposition by default. Only validated images
  may be inline. After checking access, `read_image(id)` reads a committed
  raster image for server-side use without an HTTP request.
- Let `UploadError` escape the transaction before handling it. Its `status`
  supports the responses shown above. A rolled-back deletion keeps the
  attachment. A committed deletion makes it unavailable immediately.

## Share one file between two records

For a custom relationship, use an app migration with restrictive foreign
keys. Enable uploads before running this migration. Keep the table and
relationship rules in application code.

```sql
CREATE TABLE equipment_files (
    item_id INTEGER NOT NULL REFERENCES equipment(id) ON DELETE RESTRICT,
    upload_id TEXT NOT NULL REFERENCES starter_uploads(id) ON DELETE RESTRICT,
    PRIMARY KEY (item_id, upload_id)
);
```

Authorize both records first. In the successful business write transaction
omit both owner fields and add both links. Use the join table for lookup
and permission checks in place of the generic owner fields.

```python
with get_database().write() as conn:
    file = commit_upload(conn, pending.id, draft=draft)
    conn.executemany("INSERT INTO equipment_files VALUES (?, ?)",
                     [(first_id, file.id), (second_id, file.id)])
```

To detach from one authorized record, check the last link inside the same
transaction. Handle all other app links before removing a shared file.

```python
from core.uploads import delete_upload

with get_database().write() as conn:
    removed = conn.execute("DELETE FROM equipment_files WHERE item_id=? AND upload_id=?",
                           (item_id, upload_id))
    if removed.rowcount and not conn.execute(
        "SELECT 1 FROM equipment_files WHERE upload_id=?", (upload_id,)
    ).fetchone():
        delete_upload(conn, upload_id)
```

## Cleanup and recovery

A pending upload expires after 24 hours. Upload again if the draft expires.
Requests trigger an in-memory due check. A background worker processes up
to 100 expired, interrupted or explicitly deleted files per pass, at most
once per six hours under normal operation. An idle server resumes on later
traffic. Committed files never expire, including files with custom links.

If disk space, permissions or database access fail, correct the underlying
problem and check the server logs. Interrupted writes stay private. Cleanup
retries failed removals on later passes. Avoid manually removing files or
metadata. Follow the [backup and recovery guide](backups.md) to restore
the matching database and attachments together.

<!-- {% endraw %} -->
