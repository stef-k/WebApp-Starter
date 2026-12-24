import csv
from html import unescape
from urllib.parse import parse_qs, urlsplit
import io
import re
import shutil
from pathlib import Path

import pytest
from openpyxl import load_workbook

from core.bootstrap import create_app
from core.config import load_settings, initialize, ConfigError
from core.database import Database
from core.helpers import get_data_dir, get_settings
from core.security import set_password
from examples.inventory.app import register

ROOT = Path(__file__).resolve().parents[1]
PASSWORD = "Synthetic-Password-For-Test-Only"

@pytest.fixture
def inventory(tmp_path):
    root = tmp_path / "program"
    root.mkdir()
    shutil.copytree(ROOT / "core", root / "core")
    shutil.copytree(ROOT / "examples" / "inventory" / "app", root / "app")
    data = tmp_path / "data"
    data.mkdir()
    (data / "settings.toml").write_text("[app.settings]\npage_size=2\n", encoding="utf-8")
    settings = load_settings(root=root, data_dir=data)
    set_password(settings, PASSWORD)
    Database(settings).prepare()
    app = create_app(settings, register=register)
    return app, settings

def sign_in(client):
    page = client.get("/login")
    csrf = re.search(r'name="_csrf" value="([^"]+)"', page.text).group(1)
    assert client.post("/login", data={"_csrf":csrf, "password":PASSWORD}).status_code == 302
    with client.session_transaction() as state:
        return state["_csrf"]

def add(client, csrf, tag="001", name="Desk", location="", status="available"):
    return client.post("/items/new", data={"_csrf":csrf,"tag":tag,"name":name,"location":location,"status":status})

def test_inventory_uses_overridden_index_and_auth(inventory):
    app, settings = inventory
    with app.app_context():
        assert get_settings()["app"]["settings"]["page_size"] == 2
        assert get_data_dir() == settings.data_dir
    c = app.test_client()
    assert c.get("/").status_code == 302
    assert c.get("/export").status_code == 302
    csrf = sign_in(c)
    assert b"Equipment" in c.get("/").data
    empty = c.get("/?page=9").text
    assert "No matching equipment" in empty and 'aria-label="Pagination"' not in empty
    assert c.post("/items/new", data={"tag":"1","name":"wrong"}).status_code == 400
    assert add(c, csrf).status_code == 302
    assert b"Desk" in c.get("/").data

def test_validation_unique_tags_names_and_optional_values(inventory):
    c = inventory[0].test_client()
    csrf = sign_in(c)
    assert add(c, csrf, name="   ").status_code == 400
    assert add(c, csrf, tag="Ä-001", name="Desk").status_code == 302
    failed = add(c, csrf, tag="ä-001", name="Keep this value")
    assert failed.status_code == 400 and b"Keep this value" in failed.data
    assert add(c, csrf, tag="002", name="Desk", location="").status_code == 302
    assert b"2 records" in c.get("/").data

def test_search_pagination_and_export_all_matching(inventory):
    c = inventory[0].test_client()
    csrf = sign_in(c)
    for tag in ("001", "002", "=1+1"):
        assert add(c, csrf, tag=tag, name="Έπιπλο", location="ΓΡΑΦΕΙΟ").status_code == 302
    assert add(c, csrf, tag="X", name="Other").status_code == 302
    response = c.get("/?q=γραφειο&sort=name&direction=desc&tag=a&tag=b&page=bad&page=3")
    # Greek accent is preserved; location uppercase intentionally has no accent.
    assert b"3 records" in response.data
    assert b"Page 1 of 2" in response.data
    link = unescape(re.search(r'rel="next" href="([^"]+)"', response.text)[1])
    assert parse_qs(urlsplit(link).query) == {
        "q": ["γραφειο"], "sort": ["name"], "direction": ["desc"], "tag": ["a", "b"], "page": ["2"]
    }
    last = c.get("/" + link).text
    assert "Page 2 of 2" in last and 'rel="next"' not in last and "Other" not in last
    assert "Page 2 of 2" in c.get("/?q=γραφειο&page=999").text
    rejected = c.get("/export.csv?q=γραφειο")
    assert rejected.status_code == 400 and "XLSX" in rejected.text
    assert "Content-Disposition" not in rejected.headers
    export = c.get("/export?q=γραφειο")
    wb = load_workbook(io.BytesIO(export.data))
    try:
        rows = list(wb.active.values)
        assert len(rows) == 4  # Header + three records across both pages.
        assert {r[0] for r in rows[1:]} == {"001", "002", "=1+1"}
        assert all(cell.data_type == "s" for cell in wb.active["A"])
    finally:
        wb.close()

def test_csv_download_includes_all_matching_pages(inventory):
    c = inventory[0].test_client()
    csrf = sign_in(c)
    for tag in ("001", "003", "002"):
        assert add(c, csrf, tag=tag, name="Έπιπλο").status_code == 302
    assert add(c, csrf, tag="004", name="Other").status_code == 302
    listing = c.get("/?q=Έπιπλο&sort=tag&direction=desc&page=2")
    link = re.search(r'href="(/export.csv[^"]*)"', listing.text)
    assert link and 'href="/export?' in listing.text
    download = c.get(link[1].replace("&amp;", "&"))
    assert download.mimetype == "text/csv" and "inventory.csv" in download.headers["Content-Disposition"]
    rows = list(csv.reader(io.StringIO(download.text)))
    assert rows[0] == ["Inventory tag", "Name", "Location", "Status"]
    assert [row[0] for row in rows[1:]] == ["003", "002", "001"]

def test_stale_edit_delete_and_missing(inventory):
    app, settings = inventory
    a = app.test_client()
    b = app.test_client()
    ta, tb = sign_in(a), sign_in(b)
    assert add(a, ta).status_code == 302
    assert a.get("/items/1/delete").status_code == 200
    assert b"Desk" in a.get("/").data  # GET confirmation does not delete.
    form = {"tag":"001","name":"Updated","location":"","status":"in_use","revision":"1"}
    assert a.post("/items/1/edit", data={"_csrf":ta, **form}).status_code == 302
    stale = b.post("/items/1/edit", data={"_csrf":tb, **{**form,"name":"Other edit"}})
    assert stale.status_code == 409 and b"Other edit" in stale.data
    assert b.post("/items/1/delete", data={"_csrf":tb,"revision":"1"}).status_code == 409
    assert b"Updated" in b.get("/").data
    assert b.post("/items/1/delete", data={"_csrf":tb,"revision":"2"}).status_code == 302
    assert b.get("/items/1/edit").status_code == 404
    assert b.post("/items/1/delete", data={"_csrf":tb,"revision":"2"}).status_code == 404
    assert add(a, ta).status_code == 302
    assert a.get("/items/1/edit").status_code == 404  # IDs not reused.

def test_public_read_only_never_exports_or_changes(inventory):
    _, settings = inventory
    cfg = settings.data_dir / "settings.toml"
    cfg.write_text(cfg.read_text(encoding="utf-8")+"\n[authentication]\nrequire_login=false\n", encoding="utf-8")
    app = create_app(load_settings(root=settings.resource_dir, data_dir=settings.data_dir), register=register)
    c = app.test_client()
    home = c.get("/")
    assert home.status_code == 200 and b'href="/export' not in home.data
    assert c.get("/export.csv").status_code == 302
    assert c.get("/items/new").status_code == 302
    assert c.get("/export").status_code == 302
    assert c.post("/items/new", data={"tag":"x","name":"x"}).status_code == 400

def test_required_feature_cannot_be_disabled(inventory):
    _, settings = inventory
    cfg=settings.data_dir/"settings.toml"
    cfg.write_text(cfg.read_text(encoding="utf-8")+"\n[features]\nauthentication=false\n",encoding="utf-8")
    with pytest.raises(ConfigError, match="requires"):
        create_app(load_settings(root=settings.resource_dir,data_dir=settings.data_dir), register=register)



def test_page_boundaries_and_large_navigation(inventory):
    from flask import render_template_string
    from core.pagination import paginate

    empty = paginate(0, -1)
    assert (empty.page, empty.pages, empty.offset, empty.prev_page, empty.next_page) == (1, 1, 0, None, None)
    with pytest.raises(ValueError):
        paginate(10, per_page=0)
    with pytest.raises(ValueError):
        paginate(-1)
    with pytest.raises(TypeError):
        paginate(1, True)
    with inventory[0].test_request_context("/"):
        html = render_template_string(
            '{% from "components/pagination.html" import render_pagination %}{{ render_pagination(p) }}',
            p=paginate(1_000_000, 501),
        )
        assert "Page 501 of 40000" in html and 'aria-current="page"' in html
        assert html.count("href=") <= 8 and '?page=40000"' in html


def test_inventory_requires_its_templates(inventory):
    _, settings = inventory
    (settings.template_dir / "inventory_form.html").unlink()
    with pytest.raises(ConfigError, match="paths.templates.*inventory_form.html"):
        create_app(settings, register=register)
