import webbrowser
from waitress import create_server

from .bootstrap import create_app
from .config import Settings, example_text, initialize
from .security import first_run_auth

def run(settings: Settings, *, allow_prompt: bool = True) -> None:
    # Account preparation can write to a restored installation. Validate help first.
    reference = example_text(settings.defaults, root=settings.resource_dir)
    first_run_auth(settings, allow_prompt=allow_prompt)
    app = create_app(settings)
    initialize(settings, reference=reference)
    server = settings.values["server"]
    instance = create_server(app, host=server["host"], port=server["port"], threads=server["threads"], expose_tracebacks=False)
    host = server["host"]
    display_host = "127.0.0.1" if host == "0.0.0.0" else "::1" if host == "::" else host
    if ":" in display_host:
        display_host = f"[{display_host}]"
    url = f"http://{display_host}:{server['port']}/"
    try:
        # Reserve the listener before upgrading the database. Only run() serves requests.
        if settings.values["features"]["database"]:
            app.extensions["starter_database"].prepare()
        accounts = app.extensions.get("starter_accounts")
        if accounts is not None:
            accounts.retire_removed_scopes()
        print(f"Serving at {url} (HTTP)", flush=True)
        print(f"Settings: {settings.data_dir}", flush=True)
        if server["open_browser"]:
            try:
                webbrowser.open(url)
            except (OSError, webbrowser.Error):
                pass
        instance.run()
    finally:
        instance.close()

