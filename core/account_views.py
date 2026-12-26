"""Small built-in account management UI. Business apps need no account routes."""
from flask import abort, current_app, flash, redirect, render_template, request, session, url_for

from .helpers import starter_text
from .accounts import AccountError, ROLES
from .security import current_account, login_required, roles_required


def _store():
    return current_app.extensions["starter_accounts"]


def _password(form):
    password = form.get("password", "")
    if password != form.get("confirmation", ""):
        raise AccountError("validation.mismatch")
    return password


def _form_item(item):
    """Keep submitted values and the original revision on validation failures."""
    item.update(username=request.form.get("username", ""), role=request.form.get("role", ""),
                display_name=request.form.get("display_name", item.get("display_name", "")),
                notes=request.form.get("notes", item.get("notes", "")))
    if "revision" in item:
        item.update(revision=request.form.get("revision", ""), enabled=request.form.get("enabled") == "true")
    # A legacy edit form omits both fields. An unchecked group sends only the marker.
    if "scopes_present" in request.form or "scopes" in request.form:
        item["scopes"] = request.form.getlist("scopes")
        return {"scopes": item["scopes"]}
    return {}


def register_account_views(auth):
    @auth.get("/admin/users")
    @roles_required("admin")
    def users():
        try:
            records = _store().list_users(current_account())
        except AccountError:
            abort(403)
        return render_template("starter_users.html", users=records)

    @auth.route("/admin/users/new", methods=["GET", "POST"])
    @roles_required("admin")
    def new_user():
        item = {"username":"", "role":"viewer", "enabled":True}
        error = None
        if request.method == "POST":
            grants = _form_item(item)
            try:
                _store().create(current_account(), item["username"], _password(request.form), item["role"],
                                notes=item["notes"], display_name=item["display_name"], **grants)
                flash(starter_text("accounts.created"))
                return redirect(url_for("starter_auth.users"))
            except AccountError as exc:
                error = starter_text(exc.key)
        return render_template("starter_user_form.html", item=item, roles=ROLES,
                               action=starter_text("accounts.create"), error=error, new=True), 400 if error else 200

    def target(user_id):
        try:
            row = _store().get_user(current_account(),user_id)
        except AccountError:
            abort(403)
        if row is None:
            abort(404)
        return row

    @auth.route("/admin/users/<int:user_id>/edit", methods=["GET", "POST"])
    @roles_required("admin")
    def edit_user(user_id):
        item = target(user_id)
        if item["role"] == "admin":
            # Effective Admin access is never a default assignment for demotion.
            item["scopes"] = ()
        error = None
        if request.method == "POST":
            grants = _form_item(item)
            try:
                if request.form.get("enabled") not in ("true", "false"):
                    raise AccountError("validation.status")
                _store().update(current_account(), user_id, item["revision"], item["username"],
                                item["role"], item["enabled"], notes=request.form.get("notes"),
                                display_name=item["display_name"], **grants)
                flash(starter_text("accounts.updated"))
                return redirect(url_for("starter_auth.users"))
            except AccountError as exc:
                error = starter_text(exc.key)
        return render_template("starter_user_form.html", item=item, roles=ROLES,
                               action=starter_text("accounts.edit"), error=error, new=False), 409 if error else 200

    @auth.route("/admin/users/<int:user_id>/reset", methods=["GET", "POST"])
    @roles_required("admin")
    def reset_user(user_id):
        item = target(user_id)
        error = None
        if request.method == "POST":
            try:
                _store().reset(current_account(),user_id,request.form.get("revision"),_password(request.form))
                flash(starter_text("accounts.password_reset"))
                return redirect(url_for("starter_auth.users"))
            except AccountError as exc:
                error = starter_text(exc.key)
        return render_template("starter_user_reset.html", item=item, error=error), 409 if error else 200

    @auth.route("/admin/users/<int:user_id>/delete", methods=["GET", "POST"])
    @roles_required("admin")
    def delete_user(user_id):
        item = target(user_id)
        error = None
        if request.method == "POST":
            try:
                _store().delete(current_account(),user_id,request.form.get("revision"))
                flash(starter_text("accounts.deleted"))
                return redirect(url_for("starter_auth.users"))
            except AccountError as exc:
                error = starter_text(exc.key)
        return render_template("starter_user_delete.html", item=item, error=error), 409 if error else 200

    @auth.route("/account/password", methods=["GET", "POST"])
    @login_required
    def change_password():
        error = None
        if request.method == "POST":
            try:
                _store().change_password(current_account(),request.form.get("current_password", ""),_password(request.form))
                session.clear()
                return redirect(url_for("starter_auth.login"))
            except AccountError as exc:
                error = starter_text(exc.key)
        return render_template("starter_user_password.html", error=error), 400 if error else 200
