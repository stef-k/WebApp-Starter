"""Install the documented attachment example in the disposable inventory build."""
from io import BytesIO
import re
import shutil
import tomllib
import urllib.error
import urllib.request

from PIL import Image
import tomli_w
from werkzeug.datastructures import FileStorage
from werkzeug.test import encode_multipart


def install_example(project):
    guide = (project / "docs/uploads.md").read_text(encoding="utf-8")
    app = project / "examples/inventory/app"
    defaults = app / "defaults.toml"
    settings = tomllib.loads(defaults.read_text(encoding="utf-8"))
    settings["features"]["uploads"] = True
    settings["app"]["scopes"] = tomllib.loads(guide.split("```toml\n")[1].split("```")[0])["app"]["scopes"]
    defaults.write_text(tomli_w.dumps(settings), encoding="utf-8")
    for name, block in (("routes.py", 1), ("logic.py", 2)):
        with (app / name).open("a", encoding="utf-8") as file:
            file.write("\n" + guide.split("```python\n")[block].split("```")[0])
    form = guide.split("```html\n")[1].split("```")[0]
    (app / "templates/attachments.html").write_text(form, encoding="utf-8")
    images = app.parent / "images"
    shutil.copy2(images / "0002_reports.sql", app / "migrations")
    shutil.copy2(images / "report.html", app / "templates")
    shutil.copy2(images / "reports.py", app)
    with (app / "routes.py").open("a", encoding="utf-8") as routes:
        routes.write("\nfrom . import reports\n")


def rejected(opener, request, status):
    try:
        opener.open(request, timeout=6)
    except urllib.error.HTTPError as error:
        assert error.code == status, error.code
        return
    raise AssertionError(f"Expected HTTP {status}")


def check_uploads(opener, origin):
    url = origin + "/items/2/files"
    with opener.open(url, timeout=6) as response:
        form = response.read().decode()
    token = re.search(r'name="_csrf" value="([^"]+)"', form).group(1)
    files = {"register.csv": b"tag,name\n00123,Desk\n"}
    for fmt in ("PNG", "JPEG", "WEBP"):
        photo = BytesIO()
        Image.new("RGB", (4, 3)).save(photo, format=fmt)
        files["equipment." + fmt.lower()] = photo.getvalue()
    uploads = [FileStorage(BytesIO(content), name) for name, content in files.items()]
    boundary, body = encode_multipart({"revision": "1", "files": uploads})
    request = urllib.request.Request(url, body, {"Content-Type": f"multipart/form-data; boundary={boundary}"})
    rejected(opener, request, 400)
    request.add_header("X-CSRF-Token", token)
    with opener.open(request, timeout=10) as response:
        links = re.findall(r'href="(/items/2/files/[0-9a-f]{32})">([^<]+)</a>', response.read().decode())
    assert len(links) == len(files) and {name for _, name in links} == set(files)
    for path, name in links:
        with opener.open(origin + path, timeout=6) as response:
            assert response.headers["Content-Disposition"].startswith("attachment;")
            assert response.read() == files[name]
    rejected(opener, origin + links[0][0].replace("/2/", "/1/"), 404)
    rejected(opener, request, 409)  # The first save advanced the record revision.
