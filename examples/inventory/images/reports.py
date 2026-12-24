"""Optional inventory example. Import at the end of app/routes.py."""
import secrets

from flask import abort, current_app, redirect, render_template, request, url_for
from itsdangerous import BadData, URLSafeTimedSerializer

from core.database import get_database
from core.richtext import RichTextError, editor_html, image_ids, sanitize_html
from core.security import csrf_token, roles_required, scopes_required
from core.uploads import UploadError, commit_upload, download_upload, get_upload, save_upload

from . import logic
from .routes import routes


def _item(item_id):
    try:
        return logic.get_record(item_id)
    except logic.MissingRecord:
        abort(404)


def _stored(item):
    try:
        return editor_html(item["description"])
    except RichTextError as exc:
        abort(400, description=str(exc))


def _enabled():
    return current_app.config["STARTER_SETTINGS"]["features"]["uploads"]


def _drafts():
    # Keep the session secret out of the signed payload. Each tab gets its own nonce.
    return URLSafeTimedSerializer(current_app.secret_key, salt="report:" + csrf_token())


def _valid(draft, item):
    try:
        record, revision, _ = _drafts().loads(draft, max_age=24 * 3600)
    except BadData:
        return False
    return (record, revision) == (item["id"], item["revision"])


def _url(item_id, uid, draft=None):
    return url_for("inventory.report_image", item_id=item_id, upload_id=uid, draft=draft)


@routes.post("/items/<int:item_id>/report/images")
@roles_required("admin", "editor")
@scopes_required("equipment")
def upload_image(item_id):
    if not _enabled():
        abort(404)
    draft = request.form.get("draft", "")
    if not _valid(draft, _item(item_id)):
        return {"error": "Report changed or draft expired. Reopen the report."}, 409
    file = request.files.get("file")
    if not file or not file.filename.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
        return {"error": "Choose a JPEG, PNG or WebP image."}, 400
    try:
        image = save_upload(file, draft=draft)
    except UploadError as exc:
        return {"error": str(exc)}, exc.status
    return {"id": image.id, "url": _url(item_id, image.id, draft)}


def _owned(item_id, uid, draft=None):
    try:
        file = get_upload(uid, draft=draft)
    except UploadError:
        # Keep the report readable even if private image storage is unavailable.
        current_app.logger.warning("Report image unavailable. Check upload storage.")
        return False
    if not file or not file.mime.startswith("image/"):
        return False
    if draft:
        return file.state == "pending"
    return (file.entity_type, file.entity_id) == ("report", str(item_id))


@routes.get("/items/<int:item_id>/report/images/<upload_id>")
@roles_required("admin", "editor")
@scopes_required("equipment")
def report_image(item_id, upload_id):
    item = _item(item_id)
    draft = request.args.get("draft")
    if draft:
        if not _valid(draft, item):
            abort(404)
    elif upload_id not in image_ids(_stored(item)):
        abort(404)
    try:
        if not _owned(item_id, upload_id, draft):
            abort(404)
        return download_upload(upload_id, draft=draft, inline=True)
    except UploadError as exc:
        abort(exc.status)


def _save(item, description, revision, draft, existing):
    if revision != str(item["revision"]):
        raise UploadError("Report changed. Copy your edits before reloading.", 409)
    ids = image_ids(description)
    if _enabled():
        if not _valid(draft, item):
            raise UploadError("Draft expired. Your edits are below. Replace any pending images, then save again.", 409)
    elif ids != existing:
        raise UploadError("Keep the saved images while uploads are disabled.")

    with get_database().write() as conn:
        changed = conn.execute(
            "UPDATE equipment SET description=?, revision=revision+1 WHERE id=? AND revision=?",
            (description, item["id"], item["revision"]),
        )
        if changed.rowcount != 1:
            raise UploadError("Report changed. Copy your edits before reloading.", 409)
        # Only new, retained references are claimed. Removed files stay committed.
        for uid in set(ids).difference(existing):
            image = commit_upload(conn, uid, draft=draft, entity_type="report", entity_id=item["id"])
            if not image.mime.startswith("image/"):
                raise UploadError("Choose an image for this report.")


@routes.route("/items/<int:item_id>/report", methods=["GET", "POST"])
@roles_required("admin", "editor")
@scopes_required("equipment")
def report(item_id):
    item = _item(item_id)
    description = _stored(item)
    existing = image_ids(description)
    revision = str(item["revision"])
    draft, error, status = "", None, 200
    if request.method == "POST":
        draft = request.form.get("draft", "")
        revision = request.form.get("revision", "")
        try:
            description = sanitize_html(request.form["description"])
            _save(item, description, revision, draft, existing)
            return redirect(url_for("inventory.report", item_id=item_id))
        except (RichTextError, UploadError) as exc:
            error, status = str(exc), getattr(exc, "status", 400)

    saved, previews = {}, {}
    if _enabled():
        # A stale form must not receive a ticket for someone else's newer revision.
        if revision != str(item["revision"]):
            draft = ""
        elif not _valid(draft, item):
            draft = _drafts().dumps((item_id, item["revision"], secrets.token_urlsafe(16)))
        saved = {uid: _url(item_id, uid) for uid in existing if _owned(item_id, uid)}
        previews = saved.copy()
        for uid in set(image_ids(description)).difference(existing):
            if draft and _owned(item_id, uid, draft):
                previews[uid] = _url(item_id, uid, draft)
    else:
        draft = ""
    return render_template("report.html", item=item, revision=revision, description=description,
                           draft=draft, previews=previews, saved=saved, error=error, cancel="/"), status


@routes.get("/items/<int:item_id>/report.docx", defaults={"use_template": False})
@routes.get("/items/<int:item_id>/report-template.docx", defaults={"use_template": True})
@roles_required("admin", "editor")
@scopes_required("equipment")
def export_report(item_id, use_template):
    """Export the saved revision. See docs/word-templates.md for the optional layout."""
    from core.uploads import read_image
    from core.word import (WordExportError, add_richtext, create_document,
                           download_document, render_docx, richtext_to_docx)

    item = _item(item_id)

    def resolve_image(uid):
        # The viewer can read this report. Only serve its own committed images.
        return read_image(uid) if _owned(item_id, uid) else None

    try:
        if use_template:
            document = render_docx("report.docx", {
                "tag": item["tag"],
                "findings": richtext_to_docx(item["description"], resolve_image=resolve_image),
            })
        else:
            document = create_document()
            document.add_heading(item["tag"], level=1)
            add_richtext(document, item["description"], resolve_image=resolve_image)
        return download_document(document, "report.docx")
    except WordExportError:
        current_app.logger.warning("Report export failed. Check the template and saved images.")
        abort(500, description="Could not create the report.")
