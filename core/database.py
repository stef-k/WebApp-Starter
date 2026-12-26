"""Small SQLite service: app-owned ordered SQL migrations and consistent backups."""
from __future__ import annotations

import hashlib
import os
import re
import sqlite3
import tempfile
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from flask import current_app
from .config import ConfigError, Settings, _write_once, read_utf8

def _statements(sql: str):
    part = ""
    for char in sql:
        part += char
        if char == ";" and sqlite3.complete_statement(part):
            yield part
            part = ""
    if part.strip():
        yield part

class Database:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.path = settings.data_dir / settings.values["database"]["filename"]
        self.marker = settings.data_dir / ".database-initialized"
        app_id = settings.values["app"]["id"]
        self.identity = int.from_bytes(hashlib.sha256(app_id.encode()).digest()[:4], "big") & 0x7fffffff or 1
        self.migrations_dir = settings.resource_dir / "app" / "migrations"
        self.migrations = self._migrations()

    def _migrations(self):
        paths = sorted(self.migrations_dir.glob("*.sql"))
        numbered = []
        for path in paths:
            m = re.fullmatch(r"(\d{4})_[a-zA-Z0-9_-]+\.sql", path.name)
            if not m:
                raise ConfigError(f"Invalid migration filename: {path.name}")
            numbered.append((int(m.group(1)), path))
        if not numbered or [n for n, _ in numbered] != list(range(1, len(numbered) + 1)):
            raise ConfigError("Database feature requires contiguous app/migrations/0001_name.sql, etc.")
        return numbered

    def _check_path(self):
        if self.path.is_symlink() or self.marker.is_symlink():
            raise ConfigError("Database and initialization marker cannot be symbolic links")
        if self.marker.exists():
            if read_utf8(self.marker).strip() != self.path.name:
                raise ConfigError("Configured database filename differs from established database; intentional migration is required")
            if not self.path.is_file():
                raise ConfigError(f"Configured database missing: {self.path}. Restore it; no empty database will be created.")
        if self.path.exists() and not self.path.is_file():
            raise ConfigError("Configured database is not a file")
        if not self.path.exists() and any(Path(str(self.path) + suffix).exists() for suffix in ("-wal", "-shm", "-journal")):
            raise ConfigError("Missing database with SQLite sidecars; restore consistently instead of recreating")

    def _connect(self, mode="rw", *, path=None):
        target = path or self.path
        conn = sqlite3.connect(target.resolve().as_uri() + f"?mode={mode}", uri=True, timeout=5, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def _version(self, conn):
        identity = conn.execute("PRAGMA application_id").fetchone()[0]
        if identity != self.identity:
            raise ConfigError("Database does not belong to this application")
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if version < 1 or version > len(self.migrations):
            raise ConfigError("Unsupported database schema version")
        return version

    def _migrate(self, conn, fresh=False):
        conn.execute("BEGIN IMMEDIATE")
        try:
            if fresh:
                conn.execute(f"PRAGMA application_id={self.identity}")
                version = 0
            else:
                version = self._version(conn)
            if self.settings.values["features"]["uploads"]:
                from .upload_store import prepare_upload_store
                prepare_upload_store(conn, self.settings.data_dir)
            for number, path in self.migrations[version:]:
                # App migrations must be plain SQL; prevent transaction control,
                # attaching external DBs and modifications of core version metadata.
                def authorize(action, arg1, arg2, db, trigger):
                    if action in (sqlite3.SQLITE_TRANSACTION, sqlite3.SQLITE_SAVEPOINT, sqlite3.SQLITE_ATTACH, sqlite3.SQLITE_DETACH):
                        return sqlite3.SQLITE_DENY
                    if action == sqlite3.SQLITE_PRAGMA:
                        return sqlite3.SQLITE_DENY
                    return sqlite3.SQLITE_OK
                conn.set_authorizer(authorize)
                try:
                    for statement in _statements(read_utf8(path)):
                        conn.execute(statement)
                finally:
                    conn.set_authorizer(None)
                conn.execute(f"PRAGMA user_version={number}")
            if conn.execute("PRAGMA foreign_key_check").fetchone() is not None:
                raise ConfigError("Migration violates foreign-key constraints")
            conn.commit()
        except BaseException:
            conn.rollback()
            raise

    def check_existing(self, *, reserved: bool) -> bool:
        """Check the path first and open existing storage only under the setup lock."""
        self._check_path()
        if not self.path.exists():
            return False
        if not reserved:
            return True
        # SQLite may need to roll back an interrupted write before reading identity.
        with self._connection(mode="rw", require_current=False):
            return True

    def prepare(self, *, create: bool | None = None):
        """Apply the startup decision. None retains automatic provisioning."""
        self._check_path()
        existing = self.path.exists()
        if create is True and existing:
            raise ConfigError("Database appeared during setup. Inspect the data folder before restarting.")
        if create is False or existing:
            try:
                with self._connection(mode="rw", require_current=False) as conn:
                    self._migrate(conn)
            except (ConfigError, sqlite3.Error) as exc:
                if not self.path.exists():
                    raise ConfigError(f"Database disappeared. Restore {self.path} before restarting.") from exc
                raise
        else:
            fd, filename = tempfile.mkstemp(prefix=".database-", dir=self.settings.data_dir)
            os.close(fd)
            temp = Path(filename)
            try:
                conn = self._connect(path=temp)
                try:
                    self._migrate(conn, fresh=True)
                finally:
                    conn.close()
                # Never replace an existing database; concurrent initialization fails safely.
                try:
                    os.link(temp, self.path)
                except FileExistsError as exc:
                    raise ConfigError("Another process initialized the database. Restart this application.") from exc
            finally:
                temp.unlink(missing_ok=True)
        _write_once(self.marker, self.path.name + "\n")

    @contextmanager
    def _connection(self, mode, *, require_current=True):
        self._check_path()
        if not self.path.exists():
            raise ConfigError("Configured database missing")
        conn = self._connect(mode)
        try:
            version = self._version(conn)
            if require_current and version != len(self.migrations):
                raise ConfigError("Database version differs from the running app; restart after migration.")
            yield conn
        finally:
            conn.close()

    @contextmanager
    def read(self):
        with self._connection("ro") as conn:
            conn.execute("BEGIN")
            try:
                # Revalidate under the read snapshot.
                if self._version(conn) != len(self.migrations):
                    raise ConfigError("Database version changed")
                yield conn
            finally:
                conn.rollback()

    @contextmanager
    def write(self):
        with self._connection("rw") as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                if self._version(conn) != len(self.migrations):
                    raise ConfigError("Database version changed")
                yield conn
                conn.commit()
            except BaseException:
                conn.rollback()
                raise

    def backup(self) -> Path:
        # Use SQLite's online backup API: never copy a running database file.
        directory = self.settings.data_dir / "backups"
        if directory.is_symlink():
            raise ConfigError("Backup directory cannot be a symbolic link")
        with self._connection("ro", require_current=False) as source:
            directory.mkdir(exist_ok=True)
            fd, filename = tempfile.mkstemp(prefix=".backup-", dir=directory)
            os.close(fd)
            temp = Path(filename)
            try:
                from .upload_store import snapshot_uploads

                stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
                target = directory / f"{self.path.stem}-{stamp}-{uuid.uuid4().hex[:8]}.sqlite"
                dest = sqlite3.connect(temp)
                try:
                    source.backup(dest)
                    sidecar = snapshot_uploads(dest, self.settings.data_dir, target)
                    if dest.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                        raise ConfigError("Backup integrity verification failed")
                finally:
                    dest.close()
                os.link(temp, target)
                if sidecar is not None:
                    (sidecar / "COMPLETE").touch(exist_ok=False)
                return target
            finally:
                temp.unlink(missing_ok=True)

def get_database() -> Database:
    if "starter_database" not in current_app.extensions:
        raise RuntimeError("Database feature is disabled")
    return current_app.extensions["starter_database"]

