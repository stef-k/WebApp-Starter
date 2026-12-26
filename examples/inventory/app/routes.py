from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from core.csv_export import CsvExportError, to_csv
from core.excel import ExcelExportError, to_xlsx
from core.helpers import download_file, get_logger, get_settings
from core.security import roles_required
from . import logic

routes = Blueprint("inventory", __name__)

def _search():
    return request.args.get("q", "")[:200], request.args.get("sort", "tag"), request.args.get("direction", "asc")

@routes.get("/")
def index():
    q, sort, direction = _search()
    page = request.args.get("page", 1, type=int)
    size = get_settings()["app"]["settings"]["page_size"]
    rows, pagination = logic.list_records(q, sort, direction, page, size)
    return render_template("inventory_list.html", rows=rows, pagination=pagination, q=q, sort=sort, direction=direction, statuses=logic.STATUSES)

@routes.route("/items/new", methods=["GET", "POST"])
@roles_required("admin", "editor")
def add():
    if request.method == "POST":
        try:
            logic.create_record(request.form)
        except logic.InvalidRecord as exc:
            return render_template("inventory_form.html", item=request.form, action="Add", error=str(exc), statuses=logic.STATUSES), 400
        flash("Equipment added.")
        return redirect(url_for("inventory.index"))
    return render_template("inventory_form.html", item={"status":"available"}, action="Add", error=None, statuses=logic.STATUSES)

@routes.route("/items/<int:item_id>/edit", methods=["GET", "POST"])
@roles_required("admin", "editor")
def edit(item_id):
    if request.method == "POST":
        try:
            logic.update_record(item_id, request.form)
        except logic.InvalidRecord as exc:
            return render_template("inventory_form.html", item=request.form, action="Edit", error=str(exc), statuses=logic.STATUSES), 400
        except logic.MissingRecord:
            abort(404)
        except logic.StaleRecord:
            return render_template("inventory_conflict.html", item_id=item_id, submitted=request.form, action="edit"), 409
        flash("Equipment updated.")
        return redirect(url_for("inventory.index"))
    try:
        item = logic.get_record(item_id)
    except logic.MissingRecord:
        abort(404)
    return render_template("inventory_form.html", item=item, action="Edit", error=None, statuses=logic.STATUSES)

@routes.route("/items/<int:item_id>/delete", methods=["GET", "POST"])
@roles_required("admin")
def delete(item_id):
    if request.method == "POST":
        try:
            logic.delete_record(item_id, request.form.get("revision"))
        except logic.InvalidRecord as exc:
            abort(400, description=str(exc))
        except logic.MissingRecord:
            abort(404)
        except logic.StaleRecord:
            return render_template("inventory_conflict.html", item_id=item_id, action="delete", submitted=None), 409
        flash("Equipment deleted.")
        return redirect(url_for("inventory.index"))
    try:
        item = logic.get_record(item_id)
    except logic.MissingRecord:
        abort(404)
    return render_template("inventory_delete.html", item=item)

EXPORT_HEADERS = ("Inventory tag", "Name", "Location", "Status")

@routes.get("/export")
@roles_required("admin", "editor")
def export():
    try:
        rows = logic.export_records(*_search())
        stream = to_xlsx(EXPORT_HEADERS, rows, sheet_name="Inventory")
    except (logic.InvalidRecord, ExcelExportError) as exc:
        abort(400, description=str(exc))
    return download_file(stream, "inventory.xlsx", mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

@routes.get("/export.csv")
@roles_required("admin", "editor")
def export_csv():
    try:
        stream = to_csv(EXPORT_HEADERS, logic.export_records(*_search()))
    except CsvExportError as exc:
        reference = get_logger().event("WARNING", "export", "csv", "rejected", error=exc, status=400)
        message = "Cannot export this selection as CSV. Narrow the selection or use XLSX for formula-like text."
        if reference:
            message += f" Reference {reference}"
        abort(400, description=message)
    except logic.InvalidRecord as exc:
        abort(400, description=str(exc))
    return download_file(stream, "inventory.csv", mimetype="text/csv")
