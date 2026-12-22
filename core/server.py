import webbrowser
from waitress import create_server

from .bootstrap import create_app
from .config import Settings, initialize
from .security import first_run_auth

def run(settings: Settings, *, allow_prompt: bool = True) -> None:
    first_run_auth(settings, allow_prompt=allow_prompt)
    app = create_app(settings)
    initialize(settings)
    if settings.values["features"]["database"]:
        app.extensions["starter_database"].prepare()
    server = settings.values["server"]
    instance = create_server(app, host=server["host"], port=server["port"], threads=server["threads"], expose_tracebacks=False)
    host = server["host"]
    display_host = "127.0.0.1" if host == "0.0.0.0" else "::1" if host == "::" else host
    if ":" in display_host:
        display_host = f"[{display_host}]"
    url = f"http://{display_host}:{server['port']}/"
    print(f"Serving at {url} (HTTP)", flush=True)
    print(f"Settings: {settings.data_dir}", flush=True)
    if server["open_browser"]:
        try:
            webbrowser.open(url)
        except (OSError, webbrowser.Error):
            pass
    try:
        instance.run()
    finally:
        instance.close()

