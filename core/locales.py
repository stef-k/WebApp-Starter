"""Private UTF-8 resources for the starter UI. Discovery also runs in offline create.py."""
from pathlib import Path
import re
import stat
import tomllib

LOCALE = re.compile(r"[a-z]{2,3}(?:-[A-Z]{2})?")
_FIELD = re.compile(r"\{([a-z][a-z0-9_]*)\}")
_TABLES = tomllib.loads(Path(__file__).with_name("english.toml").read_text(encoding="utf-8"))
ENGLISH = {f"{group}.{key}": text for group, values in _TABLES.items() for key, text in values.items()}
_FIELDS = {key: sorted(_FIELD.findall(text)) for key, text in ENGLISH.items()}


def declared_locales(root: Path, selected=None):
    """Match actual entry names, even on a case-insensitive filesystem."""
    directory = root / "app" / "locales"
    try:
        if directory.is_symlink() or directory.is_junction():
            return
        entries = sorted(directory.iterdir(), key=lambda path: path.name)
    except FileNotFoundError:
        return
    for path in entries:
        if selected is not None and path.name != f"{selected}.toml":
            continue
        if path.suffix != ".toml" or not LOCALE.fullmatch(path.stem):
            continue
        info = path.lstat()
        if stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
            yield path


def read_overrides(path: Path) -> dict[str, str]:
    """Reject invalid declarations without including translated values in errors."""
    from .config import ConfigError

    try:
        tables = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        raise ConfigError(f"Cannot read translation file {path}. Check permissions and UTF-8 TOML syntax.") from None
    messages = {}
    for group, entries in tables.items():
        if group not in _TABLES or not isinstance(entries, dict):
            raise ConfigError(f"{path}: expected a known translation table at {group!r}")
        for name, value in entries.items():
            key = f"{group}.{name}"
            if key not in ENGLISH:
                raise ConfigError(f"{path}: unknown translation {key!r}")
            if not isinstance(value, str) or not value.strip():
                raise ConfigError(f"{path}: {key} must be nonblank text")
            if re.search(r"[{}]", _FIELD.sub("", value)) or sorted(_FIELD.findall(value)) != _FIELDS[key]:
                raise ConfigError(f"{path}: {key} must match the named placeholders in core/english.toml")
            messages[key] = value
    return messages


def load_messages(root: Path, locale: str):
    """Load only the selected locale, before any installation writes."""
    from .config import ConfigError

    try:
        path = next(declared_locales(root, locale), None)
    except OSError as exc:
        raise ConfigError(f"Cannot inspect translations in {root / 'app/locales'}") from exc
    if path:
        return ENGLISH | read_overrides(path)
    if locale != "en":
        raise ConfigError(f"Missing regular translation file: {root / 'app/locales' / (locale + '.toml')}")
    return ENGLISH.copy()


def format_message(messages, key, values):
    """Only plain named fields with an exact argument set are supported."""
    if set(_FIELDS[key]) != values.keys():
        raise ValueError(f"{key} expects arguments {_FIELDS[key]}")
    return messages[key].format_map(values)
