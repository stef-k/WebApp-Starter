# Rich text in application forms

Use these helpers only for fields that accept formatted content. Ordinary
Jinja values and account notes keep their usual escaping. The packaged
server includes the HTML sanitizer and requires no network connection.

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
<textarea id="description" name="description">{{ description }}</textarea>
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

- Each field accepts up to 256 KiB of UTF-8 before and after sanitation,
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
