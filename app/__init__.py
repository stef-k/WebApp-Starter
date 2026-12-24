"""App extension point. Add Blueprint registrations here."""
from .routes import routes
from core.config import ConfigError
from core.presentation import require_templates

def register(app):
    settings = app.config["STARTER_SETTINGS"]["app"].get("settings", {})
    if not isinstance(settings.get("about_text"), str):
        raise ConfigError("app.settings.about_text must be a string")
    app.register_blueprint(routes)
    require_templates(app, "about.html", "admin.html")

