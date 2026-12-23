"""Exercise named accounts using the real extracted inventory executable over HTTP."""
from __future__ import annotations

import http.cookiejar
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from contextlib import contextmanager
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from core.accounts import Accounts
from core.config import load_settings
from upgrade_acceptance import extract

PWD="Synthetic-native-account-password"
NEW="Changed-native-account-password"


class Browser:
    def __init__(self,origin):
        self.origin=origin
        self.opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.token=None

    def request(self,path,fields=None):
        data=None if fields is None else urllib.parse.urlencode(fields).encode()
        try:
            with self.opener.open(self.origin+path,data=data,timeout=8) as response:
                code=response.status;page=response.read().decode();location=response.geturl()
        except urllib.error.HTTPError as error:
            code=error.code;page=error.read().decode();location=error.geturl()
        token=re.search(r'name="_csrf" value="([^"]+)"',page)
        if token:
            self.token=token.group(1)
        return code,page,location

    def login(self,name,password=PWD):
        code,page,_=self.request("/login")
        assert code==200 and "Account login" in page,page
        return self.post("/login",username=name,password=password)

    def post(self,path,**fields):
        return self.request(path,{"_csrf":self.token,**fields})


@contextmanager
def running(args,root,port):
    p=subprocess.Popen(args,cwd=root,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    origin=f"http://127.0.0.1:{port}"
    try:
        for _ in range(120):
            if p.poll() is not None:
                raise AssertionError(p.stdout.read().decode(errors="replace"))
            try:
                code,page,_=Browser(origin).request("/")
                assert code==200 and "Account login" in page
                break
            except OSError:
                time.sleep(.15)
        else:
            raise AssertionError("Account-mode executable did not start")
        yield origin
    finally:
        if p.poll() is None:
            p.terminate()
        try:
            p.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            p.kill();p.communicate()


def main():
    archives=list((ROOT/"release").glob("inventory-example-*.zip" if sys.platform=="win32" else "inventory-example-*.tar.gz"))
    assert len(archives)==1
    with tempfile.TemporaryDirectory(prefix="starter-accounts-smoke-") as work:
        root=Path(work)
        binary=extract(archives[0],root/"Εφαρμογή")
        data=root/"private data";data.mkdir()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
        cfg=f'[server]\nport={port}\n[authentication]\nmode="accounts"\n'
        (data/"settings.toml").write_text(cfg,encoding="utf-8")
        args=[str(binary),"--data-dir",str(data),"--non-interactive"]
        refused=subprocess.run(args,cwd=root,stdin=subprocess.DEVNULL,capture_output=True,timeout=20)
        assert refused.returncode==2 and b"local setup" in refused.stderr,refused.stderr
        assert not (data/".starter-accounts.sqlite").exists()
        # Fixture only. Local hidden-password setup is separately tested; never distribute credentials.
        fixture_root=root/"fixture source"
        shutil.copytree(ROOT/"core",fixture_root/"core")
        shutil.copytree(ROOT/"examples/inventory/app",fixture_root/"app")
        settings=load_settings(root=fixture_root,data_dir=data)
        store=Accounts(settings);store.setup("admin",PWD)
        with running(args,root,port) as origin:
            admin=Browser(origin);editor=Browser(origin);viewer=Browser(origin)
            assert admin.login("admin")[0]==200
            page=admin.request("/admin/users")[1]
            assert "Manage accounts" in page
            for role in ("editor","viewer"):
                assert admin.post("/admin/users/new",username=role,password=PWD,confirmation=PWD,role=role)[0]==200
            assert editor.login("editor")[0]==200
            assert viewer.login("viewer")[0]==200
            assert viewer.request("/admin/users")[0]==403
            fields={"tag":"X1","name":"Native account test","status":"available","location":"Office"}
            assert viewer.post("/items/new",**fields)[0]==403
            assert editor.post("/items/new",**fields)[0]==200
            assert "Native account test" in viewer.request("/")[1]
            assert viewer.request("/export")[0]==403
            assert editor.request("/items/1/delete")[0]==403
            assert admin.request("/items/1/delete")[0]==200
            # The actual HTML form carries the target revision.
            page=admin.request("/admin/users/2/edit")[1]
            revision=re.search(r'name="revision" value="([^"]+)"',page).group(1)
            code,page,_=admin.post("/admin/users/2/edit",username="editor",role="viewer",enabled="true",revision=revision)
            assert code==200 and "Account updated" in page
            assert "Account login" in editor.request("/")[1]
            assert editor.login("editor")[0]==200
            assert editor.request("/items/new")[0]==403
            assert viewer.post("/account/password",current_password=PWD,password=NEW,confirmation=NEW)[0]==200
            assert viewer.login("viewer",NEW)[0]==200
            subprocess.run(args+["--backup"],cwd=root,check=True,timeout=20)
        backups=data/"backups"
        assert len(list(backups.glob("inventory-*.sqlite")))==1
        account_snapshots=list((backups/"accounts").glob("accounts-*.sqlite"))
        assert len(account_snapshots)==1
        restore=root/"restored data";restore.mkdir()
        shutil.copyfile(data/"settings.toml",restore/"settings.toml")
        shutil.copyfile(account_snapshots[0],restore/store.path.name)
        shutil.copyfile(next(backups.glob("inventory-*.sqlite")),restore/"inventory.sqlite")
        with running([str(binary),"--data-dir",str(restore),"--non-interactive"],root,port) as origin:
            restored=Browser(origin)
            assert restored.login("viewer",NEW)[0]==200
            assert "Native account test" in restored.request("/")[1]
            assert restored.request("/items/new")[0]==403
        store.path.unlink()
        refused=subprocess.run(args,cwd=root,capture_output=True,timeout=20)
        assert refused.returncode==2 and b"Account database missing" in refused.stderr,refused.stderr
        assert not store.path.exists()
    print("Native named-account smoke passed: real login, role-gated CRUD, revocation, backup and independent restore.")


if __name__=="__main__":
    main()
