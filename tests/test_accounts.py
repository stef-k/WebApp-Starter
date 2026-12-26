"""Fixed roles, real UI routes, concurrency and legacy-mode compatibility."""
import re
import shutil
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import pytest
from werkzeug.security import check_password_hash

from core.accounts import Accounts, AccountError
from core.bootstrap import create_app
from core.config import load_settings, ConfigError
from core.database import Database
from core.security import first_run_auth, prompt_password, set_password
from examples.inventory.app import register

ROOT = Path(__file__).resolve().parents[1]
PWD = "Synthetic-password-for-tests"
NEW = "Changed-synthetic-password"


def make_settings(tmp_path, inventory=False, extra=""):
    data = tmp_path / "data"
    data.mkdir()
    root = ROOT
    if inventory:
        root = tmp_path / "program"
        shutil.copytree(ROOT / "core",root / "core")
        shutil.copytree(ROOT / "examples/inventory/app",root / "app")
    (data / "settings.toml").write_text('[features]\nauthentication=true\n[authentication]\nmode="accounts"\n'+extra,encoding="utf-8")
    return load_settings(root=root,data_dir=data)


def login(client,user="admin",password=PWD):
    page=client.get("/login")
    csrf=re.search(r'name="_csrf" value="([^"]+)"',page.text).group(1)
    result=client.post("/login",data={"username":user,"password":password,"_csrf":csrf})
    return result


def token(client):
    with client.session_transaction() as state:
        return state["_csrf"]


def post(client,path,**data):
    return client.post(path,data={"_csrf":token(client),**data})


@pytest.fixture
def demo(tmp_path):
    settings=make_settings(tmp_path,inventory=True)
    store=Accounts(settings)
    store.setup("admin",PWD)
    Database(settings).prepare()
    app=create_app(settings,register=register)
    admin=app.test_client()
    assert login(admin).status_code==302
    for name in ("editor","viewer"):
        assert post(admin,"/admin/users/new",username=name,password=PWD,confirmation=PWD,role=name).status_code==302
    return app,settings,store,admin


def test_first_run_local_and_no_business_db(tmp_path):
    settings=make_settings(tmp_path)
    with pytest.raises(ConfigError,match="local setup"):
        first_run_auth(settings,allow_prompt=False)
    store=Accounts(settings)
    assert not store.path.exists()
    with patch("core.security.interactive_console",return_value=True),patch("core.security.getpass.getpass",side_effect=[PWD,PWD]):
        first_run_auth(settings)
    assert store.path.exists() and store.marker.exists()
    assert not (settings.data_dir/"app.sqlite").exists()
    assert not (settings.data_dir/"auth.json").exists()
    app=create_app(settings)
    client=app.test_client()
    assert client.get("/").status_code==302
    assert login(client).status_code==302
    assert client.get("/admin").status_code==200
    assert client.get("/admin/users").status_code==200
    with closing(sqlite3.connect(store.path)) as conn:
        hash_value=conn.execute("SELECT password_hash FROM accounts").fetchone()[0]
    assert PWD not in store.path.read_bytes().decode(errors="ignore")
    assert check_password_hash(hash_value,PWD)


def test_roles_and_direct_crud(demo):
    app,_,store,admin=demo
    visitor=app.test_client()
    assert visitor.get("/").status_code==302
    editor=app.test_client();viewer=app.test_client()
    assert login(editor,"editor").status_code==302
    assert login(viewer,"VIEWER").status_code==302
    assert b"Manage accounts" in admin.get("/").data
    assert b"Manage accounts" not in editor.get("/").data
    assert b"Add equipment" not in viewer.get("/").data
    record={"tag":"X1","name":"Desk","status":"available","location":"Office"}
    for c in (viewer,visitor):
        assert c.get("/items/new").status_code in (302,403)
    assert post(viewer,"/items/new",**record).status_code==403
    assert post(editor,"/items/new",**record).status_code==302
    assert b"Desk" in viewer.get("/").data
    assert b"Delete</a>" not in editor.get("/").data
    assert editor.get("/items/1/edit").status_code==200
    assert post(viewer,"/items/1/edit",**record,revision="1").status_code==403
    assert post(editor,"/items/1/edit",**{**record,"name":"Updated"},revision="1").status_code==302
    assert post(editor,"/items/1/delete",revision="2").status_code==403
    assert post(viewer,"/items/1/delete",revision="2").status_code==403
    assert b'href="/export' not in viewer.get("/").data
    assert b'href="/export.csv?' in editor.get("/").data
    for url in ("/export", "/export.csv"):
        assert viewer.get(url).status_code == 403
        assert editor.get(url).status_code == 200
    for path in ("/admin/users","/admin/users/new","/admin/users/1/edit","/admin/users/1/reset","/admin/users/1/delete"):
        assert editor.get(path).status_code==403
        assert viewer.get(path).status_code==403
    assert post(editor,"/admin/users/new",username="attacker",password=PWD,confirmation=PWD,role="admin").status_code==403
    assert admin.get("/items/1/delete").status_code==200
    assert b"Updated" in admin.get("/").data
    assert post(admin,"/items/1/delete",revision="2").status_code==302


def test_management_csrf_stale_revocation_and_non_reuse(demo):
    app,_,store,admin=demo
    actor=store.authenticate("admin",PWD)
    editor=store.authenticate("editor",PWD)
    viewer=store.authenticate("viewer",PWD)
    c=app.test_client();login(c,"editor")
    old=editor["revision"]
    assert admin.post(f"/admin/users/{editor['id']}/edit",data={"username":"editor","role":"viewer","enabled":"true","revision":old}).status_code==400
    assert post(admin,f"/admin/users/{editor['id']}/edit",username="editor",role="viewer",enabled="true",revision=old).status_code==302
    assert c.get("/").status_code==302
    assert post(c,"/items/new",tag="X",name="X").status_code==403
    assert post(admin,f"/admin/users/{editor['id']}/edit",username="editor",role="admin",enabled="true",revision=old).status_code==409
    assert store.authenticate("editor",PWD)["role"]=="viewer"
    assert post(admin,f"/admin/users/{viewer['id']}/reset",revision=viewer["revision"],password=NEW,confirmation=NEW).status_code==302
    assert store.authenticate("viewer",PWD) is None
    assert store.authenticate("viewer",NEW)
    live=store.authenticate("viewer",NEW)
    active=app.test_client();login(active,"viewer",NEW)
    assert post(admin,f"/admin/users/{viewer['id']}/edit",revision=live["revision"],username="viewer",role="viewer",enabled="false").status_code==302
    assert active.get("/").status_code==302
    assert store.authenticate("viewer",NEW) is None
    record=store.get_user(actor,viewer["id"])
    assert post(admin,f"/admin/users/{viewer['id']}/delete",revision=record["revision"]).status_code==302
    assert post(admin,"/admin/users/new",username="viewer",password=PWD,confirmation=PWD,role="viewer").status_code==302
    assert store.authenticate("viewer",PWD)["id"]!=viewer["id"]
    assert active.get("/").status_code==302


def test_last_admin_concurrent_guard(tmp_path):
    store=Accounts(make_settings(tmp_path))
    store.setup("admin",PWD)
    a=store.authenticate("admin",PWD)
    store.create(a,"second",PWD,"admin")
    b=store.authenticate("second",PWD)
    # Each admin attempts to delete itself concurrently. One and only one succeeds.
    def remove(actor):
        try:
            store.delete(actor,actor["id"],actor["revision"])
            return True
        except AccountError:
            return False
    with ThreadPoolExecutor(max_workers=2) as pool:
        result=list(pool.map(remove,(a,b)))
    assert sorted(result)==[False,True]
    store.validate()
    remaining=store.authenticate("admin",PWD) or store.authenticate("second",PWD)
    with pytest.raises(AccountError,match="last enabled"):
        store.update(remaining,remaining["id"],remaining["revision"],remaining["username"],"viewer",True)
    with pytest.raises(AccountError,match="last enabled"):
        store.update(remaining,remaining["id"],remaining["revision"],remaining["username"],"admin",False)


def test_self_password_reset_and_restart_revocation(demo):
    app,settings,store,_=demo
    c=app.test_client();login(c,"viewer")
    other=app.test_client();login(other,"viewer")
    assert post(c,"/account/password",current_password="wrong",password=NEW,confirmation=NEW).status_code==400
    assert post(c,"/account/password",current_password=PWD,password=NEW,confirmation=NEW).status_code==302
    assert other.get("/").status_code==302
    assert login(c,"viewer",PWD).status_code==401
    assert login(c,"viewer",NEW).status_code==302
    cookie=c.get_cookie(f"{settings.values['app']['id']}-session")
    restarted=create_app(settings,register=register).test_client()
    restarted.set_cookie(cookie.key,cookie.value)
    assert restarted.get("/").status_code==302
    with patch("core.security.interactive_console",return_value=True),patch("core.security.getpass.getpass",side_effect=[PWD,PWD]):
        prompt_password(settings,username="viewer")
    assert c.get("/").status_code==302
    assert store.authenticate("viewer",PWD)


def test_account_backup_missing_database_and_restore(tmp_path):
    settings=make_settings(tmp_path)
    store=Accounts(settings);store.setup("admin",PWD)
    actor=store.authenticate("admin",PWD)
    store.create(actor,"viewer",PWD,"viewer")
    snapshot=store.backup()
    with closing(sqlite3.connect(snapshot)) as conn:
        assert conn.execute("PRAGMA quick_check").fetchone()[0]=="ok"
    other=tmp_path/"restore";other.mkdir()
    shutil.copyfile(settings.data_dir/"settings.toml",other/"settings.toml")
    shutil.copyfile(snapshot,other/store.path.name)
    restored=Accounts(load_settings(root=ROOT,data_dir=other))
    assert restored.authenticate("viewer",PWD)
    store.path.unlink()
    with pytest.raises(ConfigError,match="missing"):
        first_run_auth(settings)
    assert not store.path.exists()


def test_validation_and_legacy_password_separate(tmp_path):
    settings=make_settings(tmp_path)
    store=Accounts(settings);store.setup("admin",PWD)
    actor=store.authenticate("admin",PWD)
    for username,role,password in [("ADMIN","viewer",PWD),("bad name","viewer",PWD),("valid","root",PWD),("valid","viewer","short")]:
        with pytest.raises(AccountError):
            store.create(actor,username,password,role)
    path=settings.data_dir/"settings.toml"
    path.write_text(path.read_text().replace('mode="accounts"','mode="password"'),encoding="utf-8")
    legacy=load_settings(root=ROOT,data_dir=settings.data_dir)
    set_password(legacy,PWD)
    # Legacy credential state and account state are independent.
    before=(settings.data_dir/"auth.json").read_bytes()
    store.reset_local("admin",NEW)
    assert (settings.data_dir/"auth.json").read_bytes()==before
    client=create_app(legacy).test_client()
    assert login(client).status_code==302
    assert client.get("/admin").status_code==200
    assert client.get("/admin/users").status_code==404
    path.write_text(path.read_text().replace('mode="password"','mode="invalid"'),encoding="utf-8")
    with pytest.raises(ConfigError,match="must be password or accounts"):
        load_settings(root=ROOT,data_dir=settings.data_dir)


def test_successful_viewer_does_not_reset_admin_failure_budget(demo):
    app,_,_,_=demo
    for n in range(5):
        c=app.test_client()
        assert login(c,"ADMIN" if n%2 else "admin","wrong").status_code==401
        # Same peer, different valid account.
        assert login(app.test_client(),"viewer").status_code==302
    assert login(app.test_client(),"Admin",PWD).status_code==429
    assert login(app.test_client(),"viewer").status_code==302


def test_v1_account_snapshot_upgrades_only_at_startup(tmp_path):
    settings = make_settings(tmp_path)
    store = Accounts(settings)
    store.setup("admin", PWD)
    actor = store.authenticate("admin", PWD)
    with closing(sqlite3.connect(store.path)) as conn:
        conn.execute("ALTER TABLE accounts DROP COLUMN notes")
        conn.execute("ALTER TABLE accounts DROP COLUMN scopes")
        conn.execute("ALTER TABLE accounts DROP COLUMN display_name")
        conn.execute("ALTER TABLE accounts DROP COLUMN last_login")
        conn.execute("PRAGMA user_version=1")
    original = store.path.read_bytes()
    with pytest.raises(ConfigError, match="upgrade"):
        create_app(settings)
    snapshot = store.backup()
    assert store.path.read_bytes() == original
    with closing(sqlite3.connect(snapshot)) as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 1
    with closing(sqlite3.connect(store.path, isolation_level=None)) as conn:
        conn.execute("UPDATE accounts SET enabled=0")
        with pytest.raises(ConfigError, match="no enabled administrator"):
            first_run_auth(settings, allow_prompt=False)
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 1
        assert "notes" not in {row[1] for row in conn.execute("PRAGMA table_info(accounts)")}
    from core.server import run
    shutil.copyfile(snapshot, store.path)
    with patch("core.server.create_server", side_effect=OSError("busy")), pytest.raises(OSError, match="busy"):
        run(settings, allow_prompt=False)
    assert store.path.read_bytes() == snapshot.read_bytes()
    with patch("core.server.create_server"):
        run(settings, allow_prompt=False)
    assert store.authenticate("admin", PWD) == actor
    assert actor["display_name"] == "admin"
    target = store.get_user(actor, actor["id"])
    assert target["notes"] == target["display_name"] == ""


def test_display_name_is_optional_and_independent_of_login(demo):
    app, _, store, admin = demo
    name = "<Άννα>"
    for username in ("first", "second"):
        assert post(admin, "/admin/users/new", username=username, role="viewer",
                    display_name=f"  {name}  ", password=PWD, confirmation=PWD).status_code == 302
    listing = admin.get("/admin/users").text
    assert listing.count("&lt;Άννα&gt;") == 2 and "first" in listing and "second" in listing
    viewer = app.test_client()
    assert login(viewer, "first").status_code == 302
    assert "&lt;Άννα&gt;" in viewer.get("/").text
    user = store.authenticate("first", PWD)
    url = f"/admin/users/{user['id']}/edit"
    fields = dict(username="renamed", role="viewer", enabled="true", revision=user["revision"])
    assert "at most 100 characters" in post(admin, url, display_name="Χ"*101, **fields).text
    assert post(admin, url, **fields).status_code == 302
    updated = store.authenticate("renamed", PWD)
    assert updated["display_name"] == name and updated["id"] == user["id"]
    fields.update(username="final", revision=updated["revision"])
    assert post(admin, url, display_name="  ", **fields).status_code == 302
    assert store.authenticate("final", PWD)["display_name"] == "final"
    assert 'name="display_name" value=""' in admin.get(url).text


def test_private_notes_and_stale_form(demo):
    app, _, store, admin = demo
    actor = store.authenticate("admin", PWD)
    note = "<ιδιωτικό>\n" + "α" * 1989
    fields = dict(username="extra", role="viewer")
    assert post(admin, "/admin/users/new", **fields, notes=note.replace("\n","\r\n"),
                password=PWD, confirmation=PWD).status_code == 302
    user = store.authenticate("extra", PWD)
    assert "notes" not in user and "notes" not in store.session_user(user["id"], user["revision"])
    assert all("notes" not in row for row in store.list_users(actor))
    url = f"/admin/users/{user['id']}/edit"
    assert "&lt;ιδιωτικό&gt;" in admin.get(url).text
    fields.update(enabled="true", revision=user["revision"])
    viewer = app.test_client()
    login(viewer, "extra")
    assert post(viewer, url, **fields, notes="").status_code == 403
    store.update(actor, user["id"], user["revision"], "extra", "viewer", True)
    target = store.get_user(actor, user["id"])
    assert target["notes"] == note
    conflict = post(admin, url, **fields, notes="stale")
    assert conflict.status_code == 409 and target["revision"] not in conflict.text
    fields.update(revision=target["revision"], username="submitted")
    invalid = post(admin, url, **fields, notes=note + "yz")
    assert "2,000" in invalid.text and "submitted" in invalid.text and "αyz" in invalid.text
    assert post(admin, url, **fields, notes="").status_code == 302
    assert store.get_user(actor, user["id"])["notes"] == ""


def test_scope_declarations_and_grant_lifecycle(tmp_path):
    from core.server import run
    from main import main

    data = make_settings(tmp_path).data_dir
    root = tmp_path / "program"
    shutil.copytree(ROOT / "core", root / "core")
    shutil.copytree(ROOT / "app", root / "app")
    defaults = root / "app/defaults.toml"
    original = defaults.read_text(encoding="utf-8")
    declared = original + '\n[app.scopes]\na="First"\nb="Second"\nab="Combined"\n'
    def read():
        return load_settings(root=root, data_dir=data)

    for invalid in ('Ab="Title"', 'a=" "', 'a=4'):
        defaults.write_text(original + '\n[app.scopes]\n' + invalid, encoding='utf-8')
        with pytest.raises(ConfigError):
            read()
    defaults.write_text(declared, encoding="utf-8")
    settings = read()
    store = Accounts(settings)
    store.setup("admin", PWD)
    admin = store.authenticate("admin", PWD)
    assert admin["scopes"] == ("a", "ab", "b")
    for bad in ("ab", ["unknown"], [1], None):
        with pytest.raises(AccountError):
            store.create(admin, "user", PWD, "viewer", scopes=bad)
    store.create(admin, "user", PWD, "viewer", scopes=["b", "a", "a"])
    user = store.authenticate("user", PWD)
    assert user["scopes"] == ("a", "b")
    active = data / "settings.toml"
    cfg = active.read_text()
    active.write_text(cfg + '\n[app.scopes]\na="Πρώτο"\n', encoding="utf-8")
    with patch("core.server.create_server"):
        run(read(), allow_prompt=False)
    assert store.session_user(user["id"], user["revision"]) == user
    defaults.write_text(original, encoding="utf-8")
    with pytest.raises(ConfigError, match="app.scopes.a"):
        read()
    active.write_text(cfg + '\n[app.settings]\nabout_text=4\n')
    with pytest.raises(ConfigError, match="about_text"):
        run(read(), allow_prompt=False)
    assert store.session_user(user["id"], user["revision"]) == user

    active.write_text(cfg)
    with patch("core.config.resources", return_value=root):
        assert main(["--check-config", "--data-dir", str(data)]) == 0
    assert store.session_user(user["id"], user["revision"]) == user
    with patch("core.server.create_server"):
        run(read(), allow_prompt=False)
    assert store.session_user(user["id"], user["revision"]) is None
    defaults.write_text(declared, encoding="utf-8")
    with patch("core.server.create_server"):
        run(read(), allow_prompt=False)
    assert store.authenticate("user", PWD)["scopes"] == ()


def test_scope_form_checks_and_session_revocation(tmp_path):
    from flask import render_template_string
    from core.security import has_scope, scopes_required

    with pytest.raises(ValueError):
        scopes_required()
    cfg = make_settings(tmp_path, inventory=True, extra='[app.scopes]\n')
    with (cfg.resource_dir / 'app/defaults.toml').open('a') as f:
        f.write('\n[app.scopes]\na="First"\nb="Second"\n')
    cfg = load_settings(root=cfg.resource_dir, data_dir=cfg.data_dir)
    store = Accounts(cfg)
    store.setup("admin", PWD)
    app = create_app(cfg, register=lambda app: None)

    @app.get("/scoped")
    @scopes_required("unknown", "a")
    def scoped():
        assert has_scope("a") and not has_scope("unknown")
        return render_template_string("{{ has_scope('a') }} {{ has_scope('unknown') }}")

    admin = app.test_client()
    editor = app.test_client()
    assert editor.get("/scoped").status_code == 302
    login(admin)
    assert admin.get("/scoped").text == "True False"
    assert 'value="a"' in admin.get("/admin/users/new").text
    fields = dict(username="reader", role="editor", password=PWD, confirmation=PWD)
    assert post(admin, "/admin/users/new", **fields, scopes="bad").status_code == 400
    assert post(admin, "/admin/users/new", **fields, scopes=["a"]).status_code == 302
    login(editor, "reader")
    assert editor.get("/scoped").text == "True False"
    actor = store.authenticate("admin", PWD)
    record = store.authenticate("reader", PWD)
    url = f"/admin/users/{record['id']}/edit"

    def edit(role="editor", **data):
        revision = store.get_user(actor, record["id"])["revision"]
        assert post(admin, url, revision=revision, username="reader", role=role,
                    enabled="true", **data).status_code == 302
        return store.get_user(actor, record["id"])["scopes"]

    assert edit() == ("a",)
    login(editor, "reader")
    assert edit(scopes_present="1") == ()
    assert editor.get("/scoped").status_code == 302
    login(editor, "reader")
    assert editor.get("/scoped").status_code == 403
    assert edit("admin", scopes=["a"]) == ("a", "b")
    assert "checked" not in admin.get(url).text
    assert edit("viewer") == ()


def test_last_login_is_optional_and_survives_restart(tmp_path):
    settings = make_settings(tmp_path, extra="track_last_login=true")
    store = Accounts(settings)
    store.setup("admin", PWD)
    app = create_app(settings)
    first = app.test_client()
    assert login(first).status_code == 302
    assert login(app.test_client()).status_code == 302
    assert "last_login" not in store.authenticate("admin", PWD)
    paths = ("/admin/users", "/admin/users/1/edit")
    for path in paths:
        page = first.get(path).text
        assert "Last successful sign-in" in page
        assert re.search(r"\d\d/\d\d/\d{4} \d\d:\d\d UTC", page)

    # A distinct old timestamp makes unintended writes detectable even in the same second.
    with closing(sqlite3.connect(store.path, isolation_level=None)) as conn:
        conn.execute("UPDATE accounts SET last_login='2025-03-19 08:42:00'")
    assert login(app.test_client(), password=NEW).status_code == 401
    assert "19/03/2025 08:42 UTC" in first.get(paths[0]).text
    config = settings.data_dir / "settings.toml"
    original = config.read_text(encoding="utf-8")
    config.write_text(original.replace("track_last_login=true", ""), encoding="utf-8")
    disabled = create_app(load_settings(root=ROOT, data_dir=settings.data_dir)).test_client()
    assert login(disabled).status_code == 302
    for path in paths:
        assert "Last successful sign-in" not in disabled.get(path).text
    config.write_text(original, encoding="utf-8")
    resumed = Accounts(load_settings(root=ROOT, data_dir=settings.data_dir))
    actor = resumed.authenticate("admin", PWD)
    assert resumed.get_user(actor, actor["id"])["last_login"] == "19/03/2025 08:42 UTC"


def test_last_login_storage_failure_does_not_prevent_login(tmp_path, caplog):
    settings = make_settings(tmp_path, extra="track_last_login=true")
    store = Accounts(settings)
    store.setup("privateuser", PWD)
    with closing(sqlite3.connect(store.path)) as conn:
        conn.execute("""CREATE TRIGGER refuse BEFORE UPDATE OF last_login ON accounts
                        BEGIN SELECT RAISE(ABORT, 'privateuser'); END""")
    client = create_app(settings).test_client()
    assert login(client, "privateuser").status_code == 302
    assert "No recorded login" in client.get("/admin/users").text
    assert "Could not record last sign-in" in caplog.text
    assert "privateuser" not in caplog.text


def test_greek_account_journey_and_error_pages(tmp_path):
    from flask import abort, render_template, render_template_string, request
    from werkzeug.exceptions import HTTPException

    from core.locales import ENGLISH, read_overrides
    from core.pagination import paginate

    root = tmp_path / "program"
    for folder in ("core", "app"):
        shutil.copytree(ROOT / folder, root / folder)
    locales = root / "app/locales"
    locales.mkdir()
    example = ROOT / "examples/locales/el.toml"
    assert read_overrides(example).keys() == ENGLISH.keys()
    text = example.read_text(encoding="utf-8").replace("Διαγραφή του λογαριασμού {username};", "<b>{username}</b>")
    (locales / "el.toml").write_text(text, encoding="utf-8")
    data = tmp_path / "data"
    data.mkdir()
    (data / "settings.toml").write_text('[app]\nlocale="el"\n[features]\nauthentication=true\n[authentication]\nmode="accounts"')
    settings = load_settings(root=root, data_dir=data)
    Accounts(settings).setup("admin", PWD)

    class UnlistedStatus(HTTPException):
        code = 499

    def register(app):
        app.add_url_rule("/unlisted", "unlisted", UnlistedStatus)
        app.add_url_rule("/custom", "custom", lambda: abort(415, description="Application advice"))
        app.add_url_rule("/json", "json", lambda: request.get_json(), methods=["POST"])
        app.add_url_rule("/unusual", "unusual", lambda: abort(418))

    app = create_app(settings, register=register)
    client = app.test_client()
    denied = login(client, password="wrong")
    assert denied.status_code == 401 and "Λανθασμένο όνομα χρήστη" in denied.text
    assert "διακριτικό CSRF" in client.post("/login").text
    assert login(client).status_code == 302
    form = client.get("/admin/users/new").text
    assert 'lang="el"' in form and 'aria-label="Εμφάνιση ή απόκρυψη μενού"' in form
    assert 'value="editor"' in form and "Συντάκτης" in form and "Αποσύνδεση" in form
    rejected = post(client, "/admin/users/new", username="<test>", role="editor", password=PWD, confirmation=PWD)
    assert rejected.status_code == 400 and "Το όνομα χρήστη" in rejected.text and "&lt;test&gt;" in rejected.text
    assert post(client, "/admin/users/new", username="test", role="editor", password=PWD, confirmation=PWD).status_code == 302
    assert "Ο λογαριασμός δημιουργήθηκε." in client.get("/admin/users").text
    with app.test_request_context():
        deletion = render_template("starter_user_delete.html", item={"username": "<name>"})
        assert "&lt;b&gt;&lt;name&gt;&lt;/b&gt;" in deletion
        assert "data-starter-submit-once" not in deletion
        guarded = render_template("starter_user_delete.html", item={"username": "demo"}, submit_once=True)
        assert "data-starter-submit-once" in guarded and 'data-pending-label="Αποθήκευση…"' in guarded
        dialog = render_template("components/confirm.html")
        assert "Επιβεβαίωση ενέργειας" in dialog and 'aria-label="Κλείσιμο"' in dialog
        pages = render_template_string(
            '{% from "components/pagination.html" import render_pagination %}{{ render_pagination(p) }}',
            p=paginate(100, 2))
        assert "Σελίδα 2 από 4" in pages and 'aria-label="Σελίδα 1"' in pages
    assert "Η σελίδα δεν βρέθηκε" in client.get("/missing").text
    assert "Application advice" in client.get("/custom").text
    unsupported = post(client, "/json")
    assert unsupported.status_code == 415 and "Η σελίδα δεν είναι διαθέσιμη." in unsupported.text
    assert "Μη διαθέσιμη σελίδα" in client.get("/unusual").text
    assert "Η σελίδα δεν είναι διαθέσιμη." in client.get("/unlisted").text
    (settings.template_dir / "base.html").write_text('{% include "missing.html" %}')
    app.jinja_env.cache.clear()
    response = post(client, "/missing")
    assert response.status_code == 404 and "Ελέγξτε αν εφαρμόστηκαν" in response.text
    assert post(client, "/logout").status_code == 302
    assert client.get("/admin/users").status_code == 302
