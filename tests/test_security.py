import json
import re
from pathlib import Path
from unittest.mock import patch

import pytest
from werkzeug.security import check_password_hash

from core.bootstrap import create_app
from core.config import ConfigError, initialize, load_settings
from core.security import first_run_auth, set_password, prompt_password

ROOT = Path(__file__).resolve().parents[1]
PASSWORD = "synthetic-Only-Not-A-Real-Password"

def configured(tmp_path, *, require_login=True, secure_cookie=False):
    data = tmp_path / "office data"
    data.mkdir()
    (data / "settings.toml").write_text(
        f"[features]\nauthentication=true\n[authentication]\nrequire_login={str(require_login).lower()}\nsecure_cookie={str(secure_cookie).lower()}\n", encoding="utf-8"
    )
    settings = load_settings(root=ROOT, data_dir=data)
    set_password(settings, PASSWORD)
    return settings

def token(client):
    response = client.get("/login")
    assert response.status_code == 200
    return re.search(r'name="_csrf" value="([^"]+)"', response.text).group(1)

def login(client):
    return client.post("/login", data={"_csrf": token(client), "password": PASSWORD})

def test_static_mode_has_no_auth_files(tmp_path):
    settings = load_settings(root=ROOT, data_dir=tmp_path / "data")
    initialize(settings)
    client = create_app(settings).test_client()
    assert client.get("/").status_code == 200
    assert client.get("/login").status_code == 404
    assert client.get("/admin").status_code == 503
    assert not (settings.data_dir / "auth.json").exists()
    assert not (settings.data_dir / ".auth-initialized").exists()

def test_auth_required_protects_static_and_dynamic(tmp_path):
    settings = configured(tmp_path)
    app = create_app(settings)
    client = app.test_client()
    assert client.get("/").status_code == 302
    assert client.get("/about").status_code == 302
    assert client.get("/style.css").status_code == 302
    assert client.get("/_starter/theme.js").status_code == 200
    assert client.get("/_starter/LICENSE").status_code == 302
    assert client.post("/login", data={"password": PASSWORD}).status_code == 400
    assert client.post("/login", data={"password": "wrong", "_csrf": token(client)}).status_code == 401
    result = login(client)
    assert result.status_code == 302
    assert "HttpOnly" in result.headers["Set-Cookie"]
    assert "SameSite=Lax" in result.headers["Set-Cookie"]
    assert PASSWORD not in result.headers["Set-Cookie"]
    assert client.get("/admin").status_code == 200
    assert client.get("/style.css").status_code == 200
    assert client.get("/admin").headers["Cache-Control"] == "no-store"
    with client.session_transaction() as s:
        new_token = s["_csrf"]
    assert client.post("/logout").status_code == 400
    assert client.get("/logout").status_code == 405
    assert client.post("/logout", data={"_csrf": new_token}).status_code == 302
    assert client.get("/admin").status_code == 302

def test_read_only_public_profile_and_protected_app_route(tmp_path):
    settings = configured(tmp_path, require_login=False)
    client = create_app(settings).test_client()
    assert client.get("/").status_code == 200
    assert client.get("/admin").status_code == 302
    assert login(client).status_code == 302
    assert client.get("/admin").status_code == 200

def test_hash_salted_and_session_rotation(tmp_path):
    settings = configured(tmp_path)
    state_path = settings.data_dir / "auth.json"
    old = json.loads(state_path.read_text(encoding="utf-8"))
    assert PASSWORD not in state_path.read_text(encoding="utf-8")
    assert check_password_hash(old["password_hash"], PASSWORD)
    client = create_app(settings).test_client()
    login(client)
    cookie = client.get_cookie(f"{settings.values['app']['id']}-session")
    assert cookie
    set_password(settings, PASSWORD)
    new = json.loads(state_path.read_text(encoding="utf-8"))
    assert old["password_hash"] != new["password_hash"]
    assert old["session_key"] != new["session_key"]
    next_client = create_app(settings).test_client()
    next_client.set_cookie(cookie.key, cookie.value)
    assert next_client.get("/admin").status_code == 302

def test_missing_credentials_never_default(tmp_path):
    settings = configured(tmp_path)
    (settings.data_dir / "auth.json").unlink()
    with pytest.raises(ConfigError, match="missing or invalid"):
        create_app(settings)

def test_auth_reserved_route_collision(tmp_path):
    settings = configured(tmp_path)
    def register(app):
        app.add_url_rule("/login", "fake", lambda: "bad")
    with pytest.raises(ConfigError, match="Conflicting route"):
        create_app(settings, register=register)

def test_rate_limit(tmp_path):
    settings = configured(tmp_path)
    client = create_app(settings).test_client()
    for _ in range(5):
        assert client.post("/login", data={"password": "wrong", "_csrf": token(client)}).status_code == 401
    assert client.post("/login", data={"password": PASSWORD, "_csrf": token(client)}).status_code == 429

def test_secure_cookie_for_proxy(tmp_path):
    app = create_app(configured(tmp_path, secure_cookie=True))
    response = app.test_client().get("/login", base_url="https://office.example")
    assert "Secure" in response.headers["Set-Cookie"]

def test_local_password_command_requires_matching_hidden_input(tmp_path):
    settings = configured(tmp_path)
    original = (settings.data_dir / "auth.json").read_bytes()
    with patch("core.security.interactive_console", return_value=True), patch("core.security.getpass.getpass", side_effect=["different-password", "not-the-same"]):
        with pytest.raises(ConfigError, match="do not match"):
            prompt_password(settings)
    assert (settings.data_dir / "auth.json").read_bytes() == original
    with patch("sys.stdin.isatty", return_value=False):
        with pytest.raises(ConfigError, match="interactive"):
            prompt_password(settings)
    assert (settings.data_dir / "auth.json").read_bytes() == original


@pytest.mark.parametrize("entry", [[KeyboardInterrupt()], [PASSWORD, KeyboardInterrupt()]])
def test_password_prompt_ctrl_c_is_a_clean_cancellation(tmp_path, entry):
    settings = configured(tmp_path)
    original = (settings.data_dir / "auth.json").read_bytes()
    with patch("core.security.interactive_console", return_value=True), patch(
        "core.security.getpass.getpass", side_effect=entry
    ):
        with pytest.raises(ConfigError, match="Password setup cancelled"):
            prompt_password(settings)
    assert (settings.data_dir / "auth.json").read_bytes() == original


@pytest.mark.parametrize("entry", [[KeyboardInterrupt()], [PASSWORD, KeyboardInterrupt()]])
def test_account_setup_ctrl_c_is_a_clean_cancellation(tmp_path, entry):
    data = tmp_path / "accounts data"
    data.mkdir()
    (data / "settings.toml").write_text(
        '[features]\nauthentication=true\n[authentication]\nmode="accounts"\n', encoding="utf-8"
    )
    settings = load_settings(root=ROOT, data_dir=data)
    with patch("core.security.interactive_console", return_value=True), patch(
        "core.security.getpass.getpass", side_effect=entry
    ):
        with pytest.raises(ConfigError, match="Password setup cancelled"):
            first_run_auth(settings)
    assert not (settings.data_dir / ".starter-accounts.sqlite").exists()
    assert not (settings.data_dir / ".accounts-initialized").exists()


def test_set_password_ctrl_c_returns_retryable_error(tmp_path, capsys):
    settings = configured(tmp_path)
    original = (settings.data_dir / "auth.json").read_bytes()
    from main import main

    with patch("core.security.interactive_console", return_value=True), patch(
        "core.security.getpass.getpass", side_effect=KeyboardInterrupt()
    ):
        assert main(["--data-dir", str(settings.data_dir), "--set-password"]) == 2
    captured = capsys.readouterr()
    assert "Password setup cancelled" in captured.err
    assert "Traceback" not in captured.err
    assert (settings.data_dir / "auth.json").read_bytes() == original

def test_redirected_stderr_not_interactive_even_if_stdin_is_character_device():
    from core.security import interactive_console
    with patch("sys.stdin.isatty", return_value=True), patch("sys.stderr.isatty", return_value=False):
        assert not interactive_console()

@pytest.mark.parametrize("key", ["stdin", "stdout", "stderr"])
@pytest.mark.parametrize("missing", [True, False])
def test_confirmation_refuses_unavailable_console(tmp_path, capsys, key, missing):
    import io
    from main import main

    active = tmp_path / "settings.toml"
    active.write_text("[features]\ndatabase=true\n[database]\nconfirm_creation=true\n")
    closed = io.TextIOWrapper(io.BytesIO())
    closed.close()
    with (
        patch("core.server.create_server") as listener,
        patch("core.server._launch_browser") as browser,
        patch("builtins.input") as prompt,
        patch("sys.stdin.isatty", return_value=True),
        patch("sys.stderr.isatty", return_value=True),
        patch("sys." + key, None if missing else closed),
    ):
        assert main(["--data-dir", str(tmp_path)]) == 2
    captured = capsys.readouterr()
    assert "Run locally" in (captured.out if key == "stderr" else captured.err)
    prompt.assert_not_called()
    browser.assert_not_called()
    listener.return_value.close.assert_called_once()
    assert list(tmp_path.iterdir()) == [active]


def test_shared_admin_scopes_and_disabled_auth(tmp_path):
    from core.security import scopes_required

    def register(app):
        app.add_url_rule("/scoped", "scoped", scopes_required("one")(lambda: "ok"))
        app.add_url_rule("/unknown", "unknown", scopes_required("other")(lambda: "no"))

    settings = configured(tmp_path)
    settings.values["app"]["scopes"] = {"one": "One"}
    client = create_app(settings, register=register).test_client()
    login(client)
    assert client.get("/scoped").status_code == 200
    assert client.get("/unknown").status_code == 403
    settings.values["features"]["authentication"] = False
    assert create_app(settings, register=register).test_client().get("/scoped").status_code == 503
