"""Create an independent source project using only Python's standard library."""
import argparse
import html
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tomllib
import unicodedata
import uuid


ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))  # Include our standard-library-only discovery code under python -I.
from core.locales import declared_locales  # noqa: E402

# Copy known sources only, including when a checkout also contains local data.
FILES = {
    ".": (".gitattributes .gitignore LICENSE README.md main.py requirements.txt requirements-build.txt "
          "settings.example.toml run.sh run.cmd build.sh build.ps1"),
    "scripts": "build.py build_example.py prepare_release.py app-release.yml guides.txt",
    "app": "__init__.py defaults.toml routes.py settings-help.toml",
    "app/migrations": "0001_initial.sql",
    "app/static": "index.html style.css",
    "app/templates": "about.html admin.html",
    "core": ("__init__.py account_views.py accounts.py bootstrap.py config.py console.py csv_export.py database.py "
             "defaults.toml diagnostics.py english.toml excel.py locales.py export_data.py helpers.py pagination.py presentation.py richtext.py security.py server.py setting_help.py setup.py word.py word_content.py "
             "upload_cleanup.py upload_files.py upload_store.py uploads.py"),
    "core/ui": ("LICENSE bootstrap.bundle.min.js bootstrap.min.css starter.css theme.js feedback.js dialogs.js confirm.js submit-once.js "
                "table-search.js editor-loader.js editor.js editor-images.js tiptap.min.js tiptap-LICENSES.txt"),
    "core/templates": ("base.html starter_account_menu.html starter_error.html starter_form.html "
                       "starter_login.html starter_password_fields.html starter_user_delete.html "
                       "starter_user_form.html starter_user_password.html starter_user_reset.html "
                       "starter_users.html welcome.html"),
    "core/templates/components": "pagination.html confirm.html feedback.html dialogs.html",
    "docs": (ROOT / "scripts/guides.txt").read_text(encoding="utf-8"),
    "examples/locales": "el.toml",
    "examples/inventory": "README.md inventory.docx",
    "examples/inventory/images": "0002_reports.sql reports.py report.html",
    "examples/inventory/app": "__init__.py defaults.toml logic.py routes.py settings-help.toml",
    "examples/inventory/app/migrations": "0001_inventory.sql",
    "examples/inventory/app/templates": ("inventory_conflict.html inventory_delete.html "
                                         "inventory_form.html inventory_list.html"),
}


def source_files():
    for directory, names in FILES.items():
        folder = ROOT / directory
        if folder.resolve(strict=True) != folder:
            raise ValueError(f"Expected a starter directory without links: {folder}")
        for name in names.split():
            path = folder / name
            if not path.is_relative_to(folder) or path.resolve(strict=True) != path or not path.is_file():
                raise ValueError(f"Expected a regular starter file: {path}")
            yield path.relative_to(ROOT)
    for path in declared_locales(ROOT):
        yield path.relative_to(ROOT)


def customize(path, name, app_id):
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".toml":
        # JSON string quoting is valid for these single-line, control-free TOML values.
        fields = {'id = "webapp-starter"': f'id = "{app_id}"',
                  'name = "Web App Starter"': 'name = ' + json.dumps(name, ensure_ascii=False)}
        if path.name == "defaults.toml":
            text += "\n[features]\n# true enables private rotating application diagnostics. false leaves console behavior unchanged.\nlogging = true\n"
        else:
            fields = {"logging = false": "logging = true", **fields}
        app = tomllib.loads(text).get("app", {})
        if app.get("id") != "webapp-starter" or app.get("name") != "Web App Starter":
            raise ValueError(f"Expected the original starter identity in {path}")
    else:
        label = html.escape(name)
        fields = {
            'data-app="webapp-starter"': f'data-app="{app_id}"',
            '<title>WebApp-Starter</title>': f'<title>{label}</title>',
            '<span class="brand-mark"></span>WebApp-Starter': f'<span class="brand-mark"></span>{label}',
            '<h1 class="display-4 fw-bold">WebApp-Starter</h1>': f'<h1 class="display-4 fw-bold">{label}</h1>',
        }
    for old, new in fields.items():
        if text.count(old) != 1:
            raise ValueError(f"Expected one {old!r} in {path}")
        text = text.replace(old, new, 1)
    return text


def create(destination, name):
    """Populate a new directory, leaving existing destinations untouched."""
    target = destination.parent.resolve(strict=True) / destination.name
    if target.is_relative_to(ROOT):
        raise ValueError("Choose a destination outside the starter directory")
    if not name.strip() or any(unicodedata.category(c) == "Cc" for c in name):
        raise ValueError("Supply a nonblank name without control characters")
    name = name.strip()
    slug = re.sub("[^a-z0-9]+", "-", name.lower()).strip("-") or "app"
    app_id = f"{slug[:51]}-{uuid.uuid4().hex[:12]}"
    sources = list(source_files())
    edits = {path: customize(ROOT / path, name, app_id) for path in (
        Path("app/defaults.toml"), Path("settings.example.toml"), Path("app/static/index.html"))}

    # Atomic reservation. Never clean up a directory we didn't create.
    target.mkdir()
    try:
        for path in sources:
            output = target / path
            if path == Path("scripts/app-release.yml"):
                output = target / ".github/workflows/release.yml"
            output.parent.mkdir(exist_ok=True, parents=True)
            if path in edits:
                output.write_text(edits[path], encoding="utf-8", newline="\n")
            else:
                shutil.copyfile(ROOT / path, output)
            if path.suffix == ".sh" and os.name != "nt":
                output.chmod(0o755)
    except BaseException as error:
        try:
            shutil.rmtree(target)
        except OSError as cleanup:
            raise OSError(f"{error}. Check partial copy at {target}: {cleanup}") from error
        raise
    print(f"Created {target}\nName: {name}\nID: {app_id}")
    print("In that directory run python -m pip install -r requirements-build.txt")
    print(r"Then use .\run.cmd and .\build.ps1" if os.name == "nt" else "Then use ./run.sh and ./build.sh")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="new directory under an existing parent")
    parser.add_argument("--name", help="application name (defaults to the directory name)")
    args = parser.parse_args()
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="backslashreplace")
    try:
        create(args.destination, args.destination.name if args.name is None else args.name)
    except (OSError, RuntimeError, ValueError) as exc:
        parser.error(str(exc))
