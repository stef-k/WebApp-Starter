from contextlib import ExitStack
from threading import Thread
import webbrowser
from waitress import create_server
from waitress.wasyncore import close_all

from .bootstrap import create_app
from .config import ConfigError, Settings, example_text, initialize
from .console import announce
from .security import first_run_auth
from .setup import reserve_setup


_BROWSER_GUIDANCE = "Could not open the browser. Open the printed URL manually."


def _open_browser(url: str) -> None:
    try:
        if webbrowser.open(url):
            return
    except (OSError, webbrowser.Error):
        pass
    announce(_BROWSER_GUIDANCE)


def _launch_browser(url: str) -> None:
    # A foreground browser may wait for its own HTTP request or for the user to exit.
    try:
        Thread(target=_open_browser, args=(url,), daemon=True).start()
    except RuntimeError:
        announce(_BROWSER_GUIDANCE)


def _shutdown(instance, channels, diagnostics, primary):
    """Release only this launch's resources, even on a partially completed bind."""
    try:
        with ExitStack() as cleanup:
            if diagnostics is not None:
                cleanup.callback(diagnostics.close)
            cleanup.callback(close_all, channels, ignore_all=True)
            if instance is not None:
                cleanup.callback(instance.close)
                cleanup.callback(instance.task_dispatcher.shutdown)
    except Exception as error:
        if primary is None:
            raise
        primary.add_note(f"Server cleanup also failed ({type(error).__name__})")


def run(settings: Settings, *, allow_prompt: bool = True, open_browser: bool | None = None) -> None:
    """Start the server. Unattended runs skip prompts and browser activation."""
    # Account preparation can write to a restored installation. Validate help first.
    reference = example_text(settings.defaults, root=settings.resource_dir)
    # Waitress reserves the port now and dispatches only once instance.run() starts.
    def dispatch(environ, start_response):
        return app(environ, start_response)

    server = settings.values["server"]
    # Waitress 3.0.2 starts workers before binding and single-listener close()
    # doesn't stop them. Keep its channel map local and defer workers until setup.
    channels = {}
    instance = None
    diagnostics = None
    primary = None
    try:
        try:
            instance = create_server(dispatch, map=channels, host=server["host"], port=server["port"],
                                     threads=0, expose_tracebacks=False)
        except ValueError as error:
            # Waitress reports address resolution failures as invalid listener settings.
            raise ConfigError("Check that server.host resolves to a local address and server.port is valid.") from error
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
        instance.task_dispatcher.set_thread_count(server["threads"])
        diagnostics.event("INFO", "server", "startup", "ready")
        host = server["host"]
        display_host = {"*": "127.0.0.1", "0.0.0.0": "127.0.0.1", "::": "::1"}.get(host, host)
        if ":" in display_host:
            display_host = f"[{display_host}]"
        url = f"http://{display_host}:{server['port']}/"
        announce(f"Serving at {url} (HTTP)")
        announce(f"Settings: {settings.data_dir}")
        if open_browser is None:
            open_browser = server["open_browser"]
        if allow_prompt and open_browser:
            _launch_browser(url)
        instance.run()
    except BaseException as error:
        primary = error
        if diagnostics is not None and isinstance(error, Exception):
            diagnostics.event("ERROR", "server", "startup", "failed", error=error)
        raise
    finally:
        _shutdown(instance, channels, diagnostics, primary)

