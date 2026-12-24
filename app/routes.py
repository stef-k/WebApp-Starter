from flask import Blueprint, render_template
from core.helpers import get_settings
from core.security import roles_required

routes = Blueprint("application", __name__)

@routes.get("/about")
def about():
    app_settings = get_settings()["app"]
    return render_template("about.html", name=app_settings["name"], about_text=app_settings["settings"]["about_text"])

@routes.get("/admin")
@roles_required("admin")
def admin():
    return render_template("admin.html")

# Uncomment or add an explicit GET / route to replace the core index.

