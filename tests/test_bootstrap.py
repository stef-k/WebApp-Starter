from __future__ import annotations
import shutil
from pathlib import Path
import tomllib

import pytest
from flask import abort

from core.config import ConfigError, example_text, initialize, load_settings
from core.bootstrap import create_app

ROOT = Path(__file__).resolve().parents[1]

@pytest.fixture
def project(tmp_path):
    root = tmp_path / "Greek πρόγραμμα"
    root.mkdir()
    for name in ("core", "app"):
        shutil.copytree(ROOT / name, root / name)
    return root

def settings(project, tmp_path):
    return load_settings(root=project, data_dir=tmp_path / "persistent data")

def test_static_and_dynamic(project, tmp_path):
    config = settings(project, tmp_path)
    assert not config.data_dir.exists()
    with create_app(config).test_client() as client:
        assert b"static homepage" in client.get("/").data
        assert client.get("/style.css").status_code == 200
        assert client.get("/static/style.css").status_code == 200
        assert b"Dynamic example" in client.get("/").data
        assert b"application-owned" in client.get("/about").data
        assert client.get("/missing").status_code == 404
        assert client.post("/style.css").status_code == 404

def test_app_index_wins_and_no_duplicate(project, tmp_path):
    config = settings(project, tmp_path)
    def register(app):
        app.add_url_rule("/", "app_index", lambda: "Business index")
    app = create_app(config, register=register)
    assert app.test_client().get("/").text == "Business index"
    assert len([r for r in app.url_map.iter_rules() if r.rule == "/" and "GET" in r.methods]) == 1

def test_default_welcome_without_static(project, tmp_path):
    shutil.rmtree(project / "app/static")
    shutil.rmtree(project / "app/templates")
    app = create_app(settings(project, tmp_path), register=lambda _: None)
    assert b"Application is running" in app.test_client().get("/").data

def test_static_fallback_never_masks_app_404(project, tmp_path):
    def register(app):
        app.add_url_rule("/style.css", "private", lambda: abort(404))
    app = create_app(settings(project, tmp_path), register=register)
    assert app.test_client().get("/style.css").status_code == 404

def test_app_route_method_restriction_not_bypassed(project, tmp_path):
    def register(app):
        app.add_url_rule("/style.css", "post", lambda: "private", methods=["POST"])
    app = create_app(settings(project, tmp_path), register=register)
    assert app.test_client().get("/style.css").status_code == 405

def test_duplicate_routes_fail(project, tmp_path):
    def register(app):
        app.add_url_rule("/a", "one", lambda: "1")
        app.add_url_rule("/a", "two", lambda: "2")
    with pytest.raises(ConfigError, match="Conflicting route"):
        create_app(settings(project, tmp_path), register=register)

@pytest.mark.parametrize("first,second", [("int:", "int:"), ("", "string:"), ("default:", "")])
def test_dynamic_route_conflicts_ignore_parameter_names(project, tmp_path, first, second):
    def register(app):
        app.add_url_rule(f"/orders/<{first}id>", "one", lambda id: "one")
        app.add_url_rule("/orders/<string(length=5):key>", "text", lambda key: "text")
        app.add_url_rule(f"/orders/<{first}key>", "save", lambda key: "saved", methods=["POST"])
        app.add_url_rule(f"/orders/<{second}order_id>", "two", lambda order_id: "two")

    with pytest.raises(ConfigError, match="one.*two"):
        create_app(settings(project, tmp_path), register=register)


def test_example_regenerated_without_overwrite(project, tmp_path):
    config = settings(project, tmp_path)
    initialize(config)
    assert tomllib.loads(config.example_path.read_text(encoding="utf-8")) == config.defaults
    active = config.data_dir / "settings.toml"
    active.write_text('[app]\nname="My App"\n[server]\nport=45001\n[features]\nauthentication=false\n[app.settings]\nabout_text="Config-driven example"\n', encoding="utf-8")
    config.example_path.unlink()
    config = settings(project, tmp_path)
    initialize(config)
    assert config.values["server"]["port"] == 45001
    assert config.values["features"]["authentication"] is False
    assert b"Config-driven example" in create_app(config).test_client().get("/about").data
    assert config.example_path.exists()
    assert "My App" in active.read_text(encoding="utf-8")

def test_missing_active_fails_with_no_changes(project, tmp_path):
    config = settings(project, tmp_path)
    initialize(config)
    active = config.data_dir / "settings.toml"
    active.unlink()
    config.example_path.unlink()
    with pytest.raises(ConfigError, match="Missing settings.toml"):
        settings(project, tmp_path)
    assert not active.exists()
    assert not config.example_path.exists()

@pytest.mark.parametrize("body", [
    '[server]\nport=true', '[server]\nport=0', '[features]\ndatabase="true"', '[app]\nid="oops"',
    '[paths]\nstatic="../core"', '[unknown]\nx=1', '[database]\nfilename="../outside.db"',
    '[authentication]\nsession_minutes=0', '[uploads]\nmax_file_size_mb=0',
    '[uploads]\nmax_file_size_mb=101', '[uploads]\nmax_file_size_mb=true',
])
def test_invalid_config_fails(project, tmp_path, body):
    config = settings(project, tmp_path)
    initialize(config)
    (config.data_dir / "settings.toml").write_text(body, encoding="utf-8")
    with pytest.raises(ConfigError):
        settings(project, tmp_path)

@pytest.mark.parametrize("setting,value", [
    ("templates", "templats"), ("templates", r"ui\templates"), ("static", r"public\u0000"),
])
def test_bad_resource_settings_stop_before_serving(tmp_path, capsys, setting, value):
    from main import main
    from unittest.mock import patch

    active = tmp_path / "settings.toml"
    active.write_text(f'[paths]\n{setting}="{value}"')
    with patch("core.server.create_server") as listen:
        for mode in ("--check-config", "--non-interactive"):
            assert main(["--data-dir", str(tmp_path), mode]) == 2
            assert f"paths.{setting}" in capsys.readouterr().err
        listen.return_value.run.assert_not_called()
    assert list(tmp_path.iterdir()) == [active]


def test_refused_setup_does_not_leave_workers(tmp_path):
    import threading
    from core.server import run

    (tmp_path / "settings.toml").write_text("[features]\ndatabase=true\n[database]\nconfirm_creation=true\n")
    config = load_settings(data_dir=tmp_path)
    # Let the OS choose an unused port for each real Waitress listener.
    config.values["server"].update(port=0, threads=2)
    before = set(threading.enumerate())
    for _ in range(2):
        with pytest.raises(ConfigError, match="Creation declined"):
            run(config, allow_prompt=False)
        assert not [t for t in threading.enumerate() if t not in before and t.name.startswith("waitress-")]


def test_foreground_browser_does_not_block_service_or_shutdown(tmp_path):
    from threading import Event, current_thread
    from unittest.mock import patch
    from main import main

    opened, release, finished = Event(), Event(), Event()

    def foreground(url):
        opened.set()
        if release.wait(3) and current_thread().daemon:
            finished.set()
        return True

    with patch("core.server.create_server") as listen, patch("webbrowser.open", side_effect=foreground) as browser:
        try:
            assert main(["--data-dir", str(tmp_path), "--open-browser"]) == 0
            listen.return_value.run.assert_called_once()
            assert opened.wait(3)
        finally:
            release.set()
        assert finished.wait(3)
        browser.assert_called_once_with("http://127.0.0.1:5003/")


@pytest.fixture
def inline_browser(monkeypatch):
    # Keep URL and diagnostic assertions synchronous when the server loop is mocked.
    from core import server
    monkeypatch.setattr(server, "_launch_browser", server._open_browser)


def test_host_validation_and_browser_url(tmp_path, capsys, inline_browser):
    from main import main
    from unittest.mock import patch

    args = ["--data-dir", str(tmp_path)]
    active = tmp_path / "settings.toml"
    for host in ("http://localhost", "localhost:5003", "[::1]"):
        active.write_text(f'[server]\nhost="{host}"')
        for mode in ("--check-config", "--non-interactive"):
            assert main(args + [mode]) == 2
            assert "server.port" in capsys.readouterr().err
    active.unlink()
    with patch("core.server.create_server") as listen, patch("core.server.webbrowser.open") as browser:
        assert main(args) == 0
        browser.assert_not_called()
        for host, display in (("::", "[::1]"), ("::1", "[::1]"), ("2001:db8::1", "[2001:db8::1]"),
                              ("0.0.0.0", "127.0.0.1"), ("*", "127.0.0.1")):
            active.write_text(f'[server]\nhost="{host}"\nport=5021\nopen_browser=true')
            assert main(args) == 0
            assert listen.call_args.kwargs["host"] == host
            url = f"http://{display}:5021/"
            browser.assert_called_once_with(url)
            assert url in capsys.readouterr().out
            browser.reset_mock()

        for flags in (["--no-browser"], ["--non-interactive"], ["--non-interactive", "--no-browser"],
                      ["--check-config", "--non-interactive"]):
            assert main(args + flags) == 0
        browser.assert_not_called()
        assert main(args) == 0
        browser.assert_called_once_with(url)
        browser.reset_mock()
        listen.side_effect = OSError("port busy")
        assert main(args) == 2
        browser.assert_not_called()


def test_unresolved_host_stops_before_setup(tmp_path, capsys):
    import socket
    from main import main
    from unittest.mock import patch

    active = tmp_path / "settings.toml"
    active.write_text('[server]\nhost="former-desktop.invalid"')
    args = ["--data-dir", str(tmp_path)]
    with (
        patch("socket.getaddrinfo", side_effect=socket.gaierror) as lookup,
        patch("core.server._launch_browser") as launch,
    ):
        assert main(args + ["--check-config"]) == 0
        lookup.assert_not_called()
        assert main(args + ["--open-browser"]) == 2
        lookup.assert_called_once()
        launch.assert_not_called()
    error = capsys.readouterr().err
    assert "server.host" in error and "server.port" in error and "Traceback" not in error
    assert list(tmp_path.iterdir()) == [active]


def test_browser_failure_keeps_serving(tmp_path, capsys, inline_browser):
    import webbrowser
    from main import main
    from unittest.mock import patch

    args = ["--data-dir", str(tmp_path)]
    with patch("core.server.create_server") as listen, patch("core.server.webbrowser.open") as browser:
        browser.side_effect = [False, OSError(), webbrowser.Error()]
        for _ in range(3):
            assert main(args + ["--open-browser"]) == 0
            browser.assert_called_once_with("http://127.0.0.1:5003/")
            assert "manually" in capsys.readouterr().out
            listen.return_value.run.assert_called_once()
            listen.reset_mock()
            browser.reset_mock()
        assert main(args) == 0
        with patch("core.server.initialize", side_effect=OSError()):
            assert main(args + ["--open-browser"]) == 2
        browser.assert_not_called()


def test_invalid_launch_combinations_do_not_start(tmp_path, capsys):
    from main import main
    from unittest.mock import patch

    data = tmp_path / "new"
    invalid = [("--open-browser", "--no-browser"), ("--non-interactive", "--open-browser"),
               ("--non-interactive", "--set-password")]
    invalid.extend((flag, command) for flag in ("--open-browser", "--no-browser")
                   for command in ("--check-config", "--set-password", "--backup"))
    with patch("main.load_settings") as load:
        for combination in invalid:
            with pytest.raises(SystemExit) as error:
                main(["--data-dir", str(data), *combination])
            assert error.value.code == 2 and "usage:" in capsys.readouterr().err
        load.assert_not_called()
    assert not data.exists()


def test_static_and_data_separate(project):
    with pytest.raises(ConfigError, match="must not overlap"):
        load_settings(root=project, data_dir=project / "app" / "static" / "data")

def test_static_symlink_to_private_file_is_not_served(project, tmp_path):
    config = settings(project, tmp_path)
    initialize(config)
    try:
        (config.static_dir / "leak.txt").symlink_to(config.data_dir / "settings.toml")
    except OSError:
        pytest.skip("symlink permission not available")
    assert create_app(config).test_client().get("/leak.txt").status_code == 404

def test_app_defaults_override_core(project, tmp_path):
    (project / "app" / "defaults.toml").write_text('[app]\nid="sample"\nname="Inventory"\n[server]\nport=4444\n[app.settings]\nabout_text="Hello from app defaults"\n', encoding="utf-8")
    config = settings(project, tmp_path)
    assert config.values["app"]["name"] == "Inventory"
    assert config.values["server"]["port"] == 4444
    assert not config.values["features"]["authentication"]
    assert b"Hello from app defaults" in create_app(config).test_client().get("/about").data



def test_reference_has_every_core_setting_and_app_help(project, tmp_path):
    from core.setting_help import CORE_HELP
    core = tomllib.loads((project / "core/defaults.toml").read_text(encoding="utf-8"))
    assert {(section, key) for section, values in core.items() for key in values} == set(CORE_HELP)
    config = settings(project, tmp_path)
    reference = example_text(config.defaults, root=project)
    assert tomllib.loads(reference) == config.defaults
    assert '# "password" uses one administrator password; "accounts"' in reference
    assert 'integer 1–64' in reference and 'integer 1–1440' in reference
    assert 'Text shown on the dynamic About page' in reference
    lines = reference.splitlines()
    for i, line in enumerate(lines):
        if ' = ' in line and not line.startswith('#'):
            assert lines[i-1].startswith('# '), line
    assert reference == (ROOT / 'settings.example.toml').read_text(encoding='utf-8')
    initialize(config)
    assert config.example_path.read_text(encoding='utf-8') == reference
    active = config.data_dir / 'settings.toml'
    old_active = active.read_bytes()
    # Existing reference is left alone, but deletion regenerates the same help.
    config.example_path.write_text('# Old reference\n', encoding='utf-8')
    initialize(config)
    assert config.example_path.read_text(encoding='utf-8') == '# Old reference\n'
    config.example_path.unlink()
    initialize(config)
    assert config.example_path.read_text(encoding='utf-8') == reference
    assert active.read_bytes() == old_active


def test_help_validation_precedes_installation(project, tmp_path, monkeypatch, capsys):
    from core.accounts import Accounts
    from main import main

    monkeypatch.setattr("core.config.resources", lambda: project)
    help_file = project / "app/settings-help.toml"
    help_file.write_text("[app.settings]\nabout_text = 10\n", encoding="utf-8")
    data = tmp_path / "fresh"
    for command in ("--check-config", "--non-interactive"):
        assert main([command, "--data-dir", str(data)]) == 2
        assert "settings-help.toml" in capsys.readouterr().err
        assert not data.exists()
    help_file.unlink()
    assert main(["--check-config", "--data-dir", str(data)]) == 0
    assert not data.exists()

    # A restored account snapshot may have no installation marker yet.
    data.mkdir()
    active = data / "settings.toml"
    original = b'[features]\nauthentication=true\n[authentication]\nmode="accounts"\n'
    active.write_bytes(original)
    store = Accounts(load_settings(root=project, data_dir=data))
    store.setup("admin", "Test-only-password-123")
    store.marker.unlink()
    help_file.write_text("[app.settings]\nabout_text = 10\n", encoding="utf-8")
    assert main(["--non-interactive", "--data-dir", str(data)]) == 2
    assert not store.marker.exists() and active.read_bytes() == original


def test_custom_reference_comments_do_not_change_complex_values(project, tmp_path):
    import tomli_w
    cfg = settings(project, tmp_path)
    cfg.defaults['app']['settings'].update({
        'quoted = key': 'A B',
        'nested': {'options': ['first', 'second'], 'date': '2027-01-01'},
        'array_tables': [{'name': 'one'}, {'name': 'two'}],
    })
    (project / 'app/settings-help.toml').write_text(tomli_w.dumps({'app': {'settings': {
        'about_text': 'First line\n[features]\nauthentication = false',
        'quoted = key': 'Developer description for a quoted key',
        'nested': {'options': 'Choose first, second or both.'},
    }}}), encoding='utf-8')
    reference = example_text(cfg.defaults, root=project)
    assert tomllib.loads(reference) == cfg.defaults
    assert '# [features]\n# authentication = false' in reference
    assert '# Developer description for a quoted key' in reference
    assert '# Choose first, second or both.' in reference
    assert 'Application-defined setting' in reference

def test_ui_routes_and_overrides(project, tmp_path):
    config = settings(project, tmp_path)
    def collision(app):
        app.add_url_rule("/_starter/theme.js", "duplicate", lambda: "")
    with pytest.raises(ConfigError, match="Conflicting route"):
        create_app(config, register=collision)

    page = config.template_dir / "about.html"
    page.write_text('{% extends "base.html" %}{% block navigation %}Custom nav{% endblock %}'
                    '{% block content %}My content{% endblock %}', encoding="utf-8")
    response = create_app(config).test_client().get("/about")
    assert b"Custom nav" in response.data and b"bootstrap.min.css" in response.data
    (config.template_dir / "base.html").write_text("Own {% block content %}{% endblock %}", encoding="utf-8")
    assert create_app(config).test_client().get("/about").text == "Own My content"


def test_html_errors_keep_http_semantics_and_app_handlers(project, tmp_path):
    def register(app):
        app.add_url_rule("/only-post", "post", lambda: "ok", methods=["POST"])
        app.add_url_rule("/custom", "custom", lambda: abort(403))
        app.register_error_handler(403, lambda e: ({"message": "custom"}, 403))
        app.add_url_rule("/broken", "broken", lambda: abort(500, description="internal details"))
    client = create_app(settings(project, tmp_path), register=register).test_client()
    method = client.get("/only-post")
    assert method.status_code == 405 and "POST" in method.headers["Allow"]
    assert b"bootstrap.min.css" in method.data
    assert client.get("/custom").json == {"message": "custom"}
    broken = client.get("/broken")
    assert broken.status_code == 500 and b"internal details" not in broken.data


def test_broken_layout_keeps_http_semantics(project, tmp_path):
    from werkzeug.exceptions import ServiceUnavailable

    class Busy(ServiceUnavailable):
        def get_headers(self, environ=None, scope=None):
            return super().get_headers(environ, scope) + [
                ("WWW-Authenticate", "Basic"), ("Content-Encoding", "gzip"),
                ("ETag", '"obsolete"'), ("Last-Modified", "Tue, 03 Jan 2023 12:00:00 GMT"),
            ]

    def register(app):
        app.add_url_rule("/busy", "busy", lambda: Busy("private", retry_after=10), methods=["POST"])
        app.add_url_rule("/custom", "custom", lambda: abort(403))
        app.register_error_handler(403, lambda e: ({"message": "custom"}, 403))

    config = settings(project, tmp_path)
    (config.template_dir / "base.html").write_text('{% include "private.html" %}')
    client = create_app(config, register=register).test_client()
    missing = client.get("/private")
    assert missing.status_code == 404 and 'href="/"' in missing.text
    assert "private" not in missing.text and "Reference" not in missing.text
    assert "trying again" not in missing.text
    head = client.head("/private")
    assert head.status_code == 404 and not head.data and head.content_length == len(missing.data)
    method = client.get("/busy")
    assert method.status_code == 405 and "POST" in method.headers["Allow"]
    busy = client.post("/busy")
    assert busy.status_code == 503 and busy.headers["Retry-After"] == "10"
    assert busy.headers["WWW-Authenticate"] == "Basic"
    assert not {"Content-Encoding", "ETag", "Last-Modified"}.intersection(busy.headers.keys())
    assert busy.content_length == len(busy.data) and busy.content_type == "text/html; charset=utf-8"
    assert busy.cache_control.no_store and "private" not in busy.text and "trying again" in busy.text
    assert client.get("/custom").json == {"message": "custom"}


def test_locales_checked_before_startup(project, tmp_path, monkeypatch, capsys):
    from main import main

    monkeypatch.setattr("core.config.resources", lambda: project)
    data = tmp_path / "fresh"
    default = project / "app/defaults.toml"
    locales = project / "app/locales"
    locales.mkdir()
    default.write_text('[app]\nlocale="../el"')
    with pytest.raises(ConfigError, match="app.locale"):
        load_settings(root=project, data_dir=data)
    default.write_text('[app]\nlocale="el-GR"')
    (locales / "el.toml").write_text("")
    (locales / "EL-gr.toml").write_text("")
    with pytest.raises(ConfigError, match="el-GR.toml"):
        load_settings(root=project, data_dir=data)
    (locales / "EL-gr.toml").unlink()
    for bad in ('[unknown]', 'nav.home=""', 'nav.home=1', 'nav.extra="private"', 'nav.home="private',
                'pagination.summary="{page}"', 'pagination.summary="{page} {pages} {pages}"',
                'pagination.summary="{page!r} {pages}"', 'pagination.summary="{page:} {pages}"',
                'pagination.summary="{page.real} {pages}"', 'pagination.summary="{page[0]} {pages}"'):
        (locales / "el-GR.toml").write_text(bad)
        assert main(["--check-config", "--data-dir", str(data)]) == 2
        error = capsys.readouterr().err
        assert "el-GR.toml" in error and "private" not in error
    assert not data.exists()


def test_starter_text_isolated_per_application(project, tmp_path):
    from core.helpers import starter_text

    locales = project / "app/locales"
    locales.mkdir()
    (locales / "en.toml").write_text('nav.home="Start"')
    (locales / "de.toml").write_text('malformed')
    english = create_app(settings(project, tmp_path))
    (locales / "de.toml").write_text('pagination.summary="{pages} total, page {page}"')
    (project / "app/defaults.toml").write_text('[app]\nlocale="de"')
    other = create_app(settings(project, tmp_path), register=lambda _: None)
    with english.app_context():
        assert starter_text("nav.home") == "Start"
        with pytest.raises(KeyError):
            starter_text("nav.extra")
        with pytest.raises(ValueError):
            starter_text("nav.home", extra=0)
        with pytest.raises(ValueError):
            starter_text("pagination.summary", page=2)
    with other.app_context():
        assert starter_text("nav.home") == "Home"
        assert starter_text("pagination.summary", page=2, pages=5) == "5 total, page 2"
    with pytest.raises(RuntimeError):
        starter_text("nav.home")
