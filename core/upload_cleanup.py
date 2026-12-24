"""Bounded recovery of abandoned uploads and explicitly authorized removals."""
import logging
from threading import Lock, Thread
from time import monotonic, time

from .upload_files import upload_path

LIFETIME = 24 * 3600
_INTERVAL = 6 * 3600
_BATCH = 100
_running = Lock()
_log = logging.getLogger(__name__)


def _claim(db):
    # The same immediate write transaction serializes expiry against record saves.
    # Delete metadata before any file I/O so restrictive foreign keys always win.
    with db.write() as conn:
        cutoff = int(time()) - LIFETIME
        rows = conn.execute("""
            SELECT id, attempted_at FROM starter_upload_deletions
            UNION ALL
            SELECT id, 0 FROM starter_uploads
            WHERE state IN ('pending', 'staging') AND created_at <= ?
            ORDER BY 2, 1 LIMIT ?
        """, (cutoff, _BATCH)).fetchall()
        if not rows:
            return []
        # Move retries to the back even if this process stops during removal.
        attempt = conn.execute("SELECT COALESCE(MAX(attempted_at),0)+1 FROM starter_upload_deletions").fetchone()[0]
        ids = []
        for uid, _ in rows:
            conn.execute("""DELETE FROM starter_uploads WHERE id=? AND state IN ('staging','pending')
                            AND created_at <= ?""", (uid, cutoff))
            if conn.execute("SELECT 1 FROM starter_uploads WHERE id=?", (uid,)).fetchone():
                continue
            conn.execute("INSERT OR REPLACE INTO starter_upload_deletions(id,attempted_at) VALUES (?,?)",
                         (uid, attempt))
            ids.append(uid)
        return ids


def cleanup(db):
    """Retry a single batch using independent connections and immutable file names."""
    removed = []
    for uid in _claim(db):
        try:
            upload_path(db.settings.data_dir, uid).unlink(missing_ok=True)
            removed.append((uid,))
        except Exception:
            _log.warning("Upload removal failed. Check storage permissions. Removal will be retried.")
    if removed:
        with db.write() as conn:
            conn.executemany("DELETE FROM starter_upload_deletions WHERE id=?", removed)


def _worker(db):
    try:
        cleanup(db)
    except Exception:
        _log.error("Upload cleanup failed. Check the business database and upload storage.")
    finally:
        _running.release()


def init_cleanup(app, db):
    """Start at most one process-wide cleanup thread when a request finds work due."""
    due = 0

    @app.after_request
    def schedule(response):
        nonlocal due
        now = monotonic()
        if now >= due and _running.acquire(blocking=False):
            due = now + _INTERVAL
            try:
                Thread(target=_worker, args=(db,), daemon=True).start()
            except Exception:
                _running.release()
                _log.error("Could not start upload cleanup. Check server resources.")
        return response
