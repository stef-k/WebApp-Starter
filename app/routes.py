from flask import Blueprint, current_app, render_template

routes = Blueprint("application", __name__)

@routes.get("/about")
def about():
    app_settings = current_app.config["STARTER_SETTINGS"]["app"]
    return render_template("about.html", name=app_settings["name"], about_text=app_settings["settings"]["about_text"])

# Uncomment or add an explicit GET / route to replace the core index.

