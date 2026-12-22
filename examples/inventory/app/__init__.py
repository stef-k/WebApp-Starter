from core.config import ConfigError
from .routes import routes

def register(app):
    config = app.config["STARTER_SETTINGS"]
    if not config["features"]["database"] or not config["features"]["authentication"]:
        raise ConfigError("The inventory example requires the database and authentication services.")
    size = config["app"].get("settings", {}).get("page_size")
    if type(size) is not int or not 1 <= size <= 100:
        raise ConfigError("app.settings.page_size must be 1–100")
    app.register_blueprint(routes)

