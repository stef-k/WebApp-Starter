import webbrowser
from waitress import create_server

from .bootstrap import create_app
from .config import Settings, example_text, initialize
from .security import first_run_auth
from .setup import reserve_setup

def _open_browser(url: str) -> None:
    try:
        if webbrowser.open(url):
            return
    except (OSError, webbrowser.Error):
        pass
    print("Could not open the browser. Open the printed URL manually.", flush=True)


def run(settings: Settings, *, allow_prompt: bool = True, open_browser: bool | None = None) -> None:
    """Start the server. Unattended runs skip prompts and browser activation."""
    # Account preparation can write to a restored installation. Validate help first.
    reference = example_text(settings.defaults, root=settings.resource_dir)
    # Waitress reserves the port now and dispatches only once instance.run() starts.
    def dispatch(environ, start_response):
        return app(environ, start_response)

    server = settings.values["server"]
    instance = create_server(dispatch, host=server["host"], port=server["port"], threads=server["threads"], expose_tracebacks=False)
    diagnostics = None
    try:
        with reserve_setup(settings, allow_prompt=allow_prompt) as create:
            first_run_auth(settings, allow_prompt=allow_prompt)
            app = create_app(settings)
            initialize(settings, reference=reference)
            if settings.values["features"]["database"]:
                app.extensions["starter_database"].prepare(create=create)
            accounts = app.extensions.get("starter_accounts")
            if accounts is not None:
                accounts.retire_removed_scopes()
        diagnostics = app.extensions["starter_diagnostics"]
        diagnostics.activate(settings)
        diagnostics.event("INFO", "server", "startup", "ready")
        host = server["host"]
        display_host = "127.0.0.1" if host == "0.0.0.0" else "::1" if host == "::" else host
        if ":" in display_host:
            display_host = f"[{display_host}]"
        url = f"http://{display_host}:{server['port']}/"
        print(f"Serving at {url} (HTTP)", flush=True)
        print(f"Settings: {settings.data_dir}", flush=True)
        if open_browser is None:
            open_browser = server["open_browser"]
        if allow_prompt and open_browser:
            _open_browser(url)
        instance.run()
    except Exception as error:
        if diagnostics is not None:
            diagnostics.event("ERROR", "server", "startup", "failed", error=error)
        raise
    finally:
        try:
            instance.close()
        finally:
            if diagnostics is not None:
                diagnostics.close()

