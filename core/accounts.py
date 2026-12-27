"""Core-owned named accounts, separate from optional business SQLite storage."""
from __future__ import annotations

import logging
import os
import re
import secrets
import sqlite3
import tempfile
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from werkzeug.security import check_password_hash, generate_password_hash

from .locales import ENGLISH
from .config import ConfigError, Settings, _write_once, read_utf8, initialize

ROLES = ("admin", "editor", "viewer")
_UNSET = object()


class AccountError(ValueError):
    """Keep English for local setup and a stable translation key for the web UI."""

    def __init__(self, key):
        self.key = key
        super().__init__(ENGLISH.get(key, key))  # Local reset can raise a CLI-only message.


def username_key(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", value):
        raise AccountError("validation.username")
    return value.lower()


def password_hash(password: str) -> str:
    if not isinstance(password, str) or not 12 <= len(password) <= 1024:
        raise AccountError("validation.password")
    return generate_password_hash(password, method="scrypt")


def _display_name(value: str) -> str:
    if not isinstance(value, str) or len(value.strip()) > 100:
        raise AccountError("validation.display_name")
    return value.strip()


def _notes(value: str) -> str:
    if not isinstance(value, str):
        raise AccountError("validation.notes_text")
    # Browsers submit textarea line breaks as CRLF. Count one character per line break.
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    if len(value) > 2000:
        raise AccountError("validation.notes_length")
    return value


def _revision() -> str:
    return secrets.token_hex(16)


class Accounts:
    # Hidden, fixed path cannot collide with the configurable business filename.
    def __init__(self, settings: Settings):
        self.settings = settings
        self.path = settings.data_dir / ".starter-accounts.sqlite"
        self.marker = settings.data_dir / ".accounts-initialized"
        self.app_id = settings.values["app"]["id"]
        self.scopes = settings.values["app"].get("scopes", {})

    def _has_sidecars(self):
        return any(os.path.lexists(str(self.path) + suffix) for suffix in ("-wal", "-shm", "-journal"))

    def _standalone_state(self):
        if self._has_sidecars():
            return None
        info = self.path.stat()
        return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns

    def _check_path(self):
        if self.path.is_symlink() or self.marker.is_symlink():
            raise ConfigError("Account storage cannot be a symbolic link")
        if self.marker.exists() and read_utf8(self.marker).strip() != self.app_id:
            raise ConfigError("Account storage belongs to another application")
        if self.path.exists() and not self.path.is_file():
            raise ConfigError("Account storage is not a file")
        if not self.path.exists() and (self.marker.exists() or self._has_sidecars()):
            raise ConfigError("Account database missing. Restore it; no accounts will be recreated.")

    def is_fresh(self):
        self._check_path()
        return not self.path.exists()

    def _validate(self, conn, allow_previous):
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if version not in (1, 2, 3, 4, 5):
            raise ConfigError("Unsupported account database schema")
        row = conn.execute("SELECT value FROM metadata WHERE name='app_id'").fetchone()
        if row is None or row[0] != self.app_id:
            raise ConfigError("Account database belongs to another application")

        if version < 5 and not allow_previous:
            raise ConfigError("Account database upgrade pending. Back up the data and start the server normally.")

    @contextmanager
    def _connection(self, write=False, *, allow_previous=False, preflight=False, require_standalone=False):
        self._check_path()
        if not self.path.exists():
            raise ConfigError("Account mode requires local setup. Run --set-password before unattended startup.")
        mode = "rw" if write else "ro"
        uri = self.path.resolve().as_uri() + f"?mode={mode}"
        # A regular read-only open can create WAL sidecars. Only inspect a
        # standalone file this way, never live queries or uncheckpointed WAL data.
        before = self._standalone_state() if preflight and not write else None
        if require_standalone and before is None:
            raise ConfigError("Cannot check account storage without changing SQLite sidecars. "
                              "Stop the service, use normal startup for recovery, then stop and recheck. "
                              "An inactive rollback journal (-journal) may persist until the next "
                              "routine account update. If it remains, stop and recheck after that update. "
                              "Do not delete the sidecars.")
        if before is not None:
            uri += "&immutable=1"
        conn = sqlite3.connect(uri, uri=True, timeout=5, isolation_level=None)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            self._validate(conn, allow_previous)
            yield conn
            if write:
                conn.commit()
            else:
                conn.rollback()
                if before is not None and self._standalone_state() != before:
                    raise ConfigError("Account storage changed during validation. Inspect the folder and retry.")
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _require_admin(self, conn):
        if not conn.execute("SELECT 1 FROM accounts WHERE enabled=1 AND role='admin'").fetchone():
            raise ConfigError("Account database has no enabled administrator; restore a valid backup")

    def validate(self, *, allow_previous=False, require_standalone=False):
        with self._connection(allow_previous=allow_previous, preflight=True,
                              require_standalone=require_standalone) as conn:
            self._require_admin(conn)

    def prepare(self):
        """Upgrade supported account stores atomically during server startup."""
        with self._connection(write=True, allow_previous=True) as conn:
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            if version == 1:
                conn.execute("ALTER TABLE accounts ADD COLUMN notes TEXT NOT NULL DEFAULT ''")
            if version < 3:
                conn.execute("ALTER TABLE accounts ADD COLUMN scopes TEXT NOT NULL DEFAULT ''")
            if version < 4:
                conn.execute("ALTER TABLE accounts ADD COLUMN display_name TEXT NOT NULL DEFAULT ''")
            if version < 5:
                conn.execute("ALTER TABLE accounts ADD COLUMN last_login TEXT")
                conn.execute("PRAGMA user_version=5")
            self._require_admin(conn)

    def retire_removed_scopes(self):
        """Remove obsolete grants only once the application has passed startup checks."""
        with self._connection(write=True) as conn:
            rows = conn.execute("SELECT id, scopes FROM accounts WHERE scopes != ''").fetchall()
            for row in rows:
                retained = ",".join(self._active_keys(row["scopes"]))
                if retained != row["scopes"]:
                    conn.execute("UPDATE accounts SET scopes=?, revision=? WHERE id=?",
                                 (retained, _revision(), row["id"]))

    def setup(self, username, password):
        key = username_key(username)
        hashed = password_hash(password)
        if not self.is_fresh():
            raise ConfigError("Account database already exists; use local password reset")
        initialize(self.settings)
        fd, name = tempfile.mkstemp(prefix=".accounts-", dir=self.path.parent)
        os.close(fd)
        temp = Path(name)
        try:
            conn = sqlite3.connect(temp)
            try:
                conn.executescript("""CREATE TABLE metadata(name TEXT PRIMARY KEY, value TEXT NOT NULL);
                    CREATE TABLE accounts(id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL, username_key TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('admin','editor','viewer')),
                    enabled INTEGER NOT NULL CHECK(enabled IN (0,1)), revision TEXT NOT NULL,
                    notes TEXT NOT NULL DEFAULT '', scopes TEXT NOT NULL DEFAULT '',
                    display_name TEXT NOT NULL DEFAULT '', last_login TEXT);
                    PRAGMA user_version=5;""")
                conn.execute("INSERT INTO metadata VALUES ('app_id', ?)", (self.app_id,))
                conn.execute("INSERT INTO accounts(username,username_key,password_hash,role,enabled,revision) VALUES(?,?,?,'admin',1,?)", (username,key,hashed,_revision()))
                conn.commit()
            finally:
                conn.close()
            try:
                os.link(temp, self.path)
            except FileExistsError as exc:
                raise ConfigError("Another process initialized accounts; restart") from exc
            _write_once(self.marker, self.app_id + "\n")
        finally:
            temp.unlink(missing_ok=True)

    def _active_keys(self, stored):
        # Scope identifiers cannot contain commas. Store sorted, unique keys.
        return tuple(key for key in stored.split(",") if key in self.scopes)

    def _assignments(self, role, keys):
        if not isinstance(keys, (list, tuple, set, frozenset)):
            raise AccountError("validation.scopes")
        if any(not isinstance(key, str) or key not in self.scopes for key in keys):
            raise AccountError("validation.unknown_scope")
        return "" if role == "admin" else ",".join(sorted(set(keys)))

    def _public(self, row):
        if row is None:
            return None
        account = {k: row[k] for k in ("id", "username", "role", "enabled", "revision")}
        account["display_name"] = row["display_name"] or row["username"]
        account["scopes"] = tuple(sorted(self.scopes)) if row["role"] == "admin" else self._active_keys(row["scopes"])
        return account

    def authenticate(self, username, password):
        try:
            key = username_key(username)
        except AccountError:
            return None
        if not isinstance(password, str) or len(password) > 1024:
            return None
        with self._connection() as conn:
            row = conn.execute("SELECT * FROM accounts WHERE username_key=?", (key,)).fetchone()
            # Always check a scrypt hash for valid-shaped attempts (including unknown users).
            fallback = conn.execute("SELECT password_hash FROM accounts LIMIT 1").fetchone()[0]
            hashed = row["password_hash"] if row else fallback
        valid = check_password_hash(hashed, password)
        return self._public(row) if valid and row and row["enabled"] else None

    def record_login(self, user):
        """Best-effort UTC timestamp for an authenticated named web session."""
        if not self.settings.values["authentication"]["track_last_login"]:
            return
        try:
            with self._connection(write=True) as conn:
                # A concurrent admin edit invalidates this login. Never rotate the revision here.
                conn.execute("UPDATE accounts SET last_login=CURRENT_TIMESTAMP "
                             "WHERE id=? AND enabled=1 AND revision=?", (user["id"], user["revision"]))
        except (sqlite3.Error, OSError, ConfigError, UnicodeError):
            logging.getLogger(__name__).warning("Could not record last sign-in in account storage.")

    def session_user(self, user_id, revision):
        if type(user_id) is not int or not isinstance(revision, str):
            return None
        with self._connection() as conn:
            row = conn.execute("SELECT * FROM accounts WHERE id=? AND revision=? AND enabled=1", (user_id,revision)).fetchone()
            return self._public(row)

    def _admin(self, conn, actor):
        if actor is None or not conn.execute("SELECT 1 FROM accounts WHERE id=? AND revision=? AND enabled=1 AND role='admin'", (actor["id"],actor["revision"])).fetchone():
            raise AccountError("validation.admin")

    def _admin_record(self, row):
        account = self._public(row)
        if self.settings.values["authentication"]["track_last_login"]:
            stamp = row["last_login"]
            account["last_login"] = datetime.fromisoformat(stamp).strftime("%d/%m/%Y %H:%M UTC") if stamp else None
        return account

    def list_users(self, actor):
        with self._connection() as conn:
            self._admin(conn, actor)
            return [self._admin_record(row) for row in conn.execute("SELECT * FROM accounts ORDER BY username_key")]

    def get_user(self, actor, user_id):
        """Return editable values, including the stored name before username fallback."""
        with self._connection() as conn:
            self._admin(conn, actor)
            row = conn.execute("SELECT * FROM accounts WHERE id=?", (user_id,)).fetchone()
            return dict(self._admin_record(row), notes=row["notes"], display_name=row["display_name"]) if row else None

    def _role(self, role):
        if role not in ROLES:
            raise AccountError("validation.role")

    def create(self, actor, username, password, role, *, notes="", scopes=(), display_name=""):
        """Create an account with an optional display name, notes and declared scope keys."""
        display_name = _display_name(display_name)
        assignments = self._assignments(role, scopes)
        notes = _notes(notes)
        key = username_key(username)
        self._role(role)
        hashed = password_hash(password)
        with self._connection(write=True) as conn:
            self._admin(conn, actor)
            try:
                conn.execute("INSERT INTO accounts(username,username_key,password_hash,role,enabled,revision,notes,scopes,display_name) "
                             "VALUES(?,?,?,?,1,?,?,?,?)", (username,key,hashed,role,_revision(),notes,assignments,display_name))
            except sqlite3.IntegrityError as exc:
                raise AccountError("validation.duplicate") from exc

    def _target(self, conn, user_id, expected):
        row = conn.execute("SELECT * FROM accounts WHERE id=?", (user_id,)).fetchone()
        if row is None or row["revision"] != expected:
            raise AccountError("validation.conflict")
        return row

    def _keep_admin(self, conn, user_id):
        if not conn.execute("SELECT 1 FROM accounts WHERE id<>? AND role='admin' AND enabled=1", (user_id,)).fetchone():
            raise AccountError("validation.last_admin")

    def update(self, actor, user_id, expected, username, role, enabled, *, notes=None, scopes=_UNSET, display_name=_UNSET):
        """Omitted optional fields stay unchanged. Admins never store explicit assignments."""
        key = username_key(username)
        self._role(role)
        if type(enabled) is not bool:
            raise AccountError("validation.status")
        with self._connection(write=True) as conn:
            self._admin(conn, actor)
            row = self._target(conn, user_id, expected)
            notes = row["notes"] if notes is None else _notes(notes)
            display_name = row["display_name"] if display_name is _UNSET else _display_name(display_name)
            if scopes is _UNSET:
                assignments = "" if "admin" in (role, row["role"]) else row["scopes"]
            else:
                assignments = self._assignments(role, scopes)
            if row["role"] == "admin" and row["enabled"] and (role != "admin" or not enabled):
                self._keep_admin(conn,user_id)
            try:
                conn.execute("UPDATE accounts SET username=?,username_key=?,role=?,enabled=?,revision=?,notes=?,scopes=?,display_name=? "
                             "WHERE id=?", (username,key,role,int(enabled),_revision(),notes,assignments,display_name,user_id))
            except sqlite3.IntegrityError as exc:
                raise AccountError("validation.duplicate") from exc

    def delete(self, actor, user_id, expected):
        with self._connection(write=True) as conn:
            self._admin(conn, actor)
            row = self._target(conn,user_id,expected)
            if row["role"] == "admin" and row["enabled"]:
                self._keep_admin(conn,user_id)
            conn.execute("DELETE FROM accounts WHERE id=?", (user_id,))

    def reset(self, actor, user_id, expected, password):
        hashed = password_hash(password)
        with self._connection(write=True) as conn:
            self._admin(conn, actor)
            self._target(conn,user_id,expected)
            conn.execute("UPDATE accounts SET password_hash=?,revision=? WHERE id=?", (hashed,_revision(),user_id))

    def reset_local(self, username, password):
        key = username_key(username)
        hashed = password_hash(password)
        with self._connection(write=True) as conn:
            if conn.execute("UPDATE accounts SET password_hash=?,revision=? WHERE username_key=?", (hashed,_revision(),key)).rowcount != 1:
                raise AccountError("No such account; local reset does not create or promote users.")

    def change_password(self, actor, old_password, new_password):
        if not isinstance(old_password,str) or len(old_password)>1024:
            raise AccountError("validation.current_password")
        hashed = password_hash(new_password)
        with self._connection(write=True) as conn:
            row = self._target(conn,actor["id"],actor["revision"])
            if not row["enabled"] or not check_password_hash(row["password_hash"], old_password):
                raise AccountError("validation.current_password")
            conn.execute("UPDATE accounts SET password_hash=?,revision=? WHERE id=?", (hashed,_revision(),actor["id"]))

    def backup(self):
        # Do not back up a running database by copying its file.
        self.validate(allow_previous=True)
        directory = self.settings.data_dir / "backups"
        if directory.is_symlink():
            raise ConfigError("Backup directory cannot be a symbolic link")
        directory.mkdir(exist_ok=True)
        directory = directory / "accounts"
        if directory.is_symlink():
            raise ConfigError("Account backup directory cannot be a symbolic link")
        directory.mkdir(exist_ok=True)
        fd,name = tempfile.mkstemp(prefix=".accounts-backup-",dir=directory)
        os.close(fd)
        temp = Path(name)
        try:
            source = sqlite3.connect(self.path.resolve().as_uri()+"?mode=ro",uri=True)
            try:
                dest = sqlite3.connect(temp)
                try:
                    source.backup(dest)
                    if dest.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                        raise ConfigError("Account backup integrity verification failed")
                finally:
                    dest.close()
            finally:
                source.close()
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            target = directory / f"accounts-{stamp}-{uuid.uuid4().hex[:8]}.sqlite"
            os.link(temp,target)
            return target
        finally:
            temp.unlink(missing_ok=True)
