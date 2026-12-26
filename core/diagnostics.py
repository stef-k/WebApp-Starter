"""Private, bounded JSON diagnostics for one serving application."""
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import re
import sqlite3
import stat
import sys
from threading import RLock
from weakref import WeakValueDictionary, ref

from flask import has_request_context, request
from flask.globals import request_ctx

from .helpers import generate_id, utc_now


_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
_METHODS = ("GET", "HEAD", "POST", "PUT", "DELETE", "CONNECT", "OPTIONS", "TRACE", "PATCH")
_LABEL = re.compile("[a-z0-9_]{1,40}")
_NAME = re.compile("[a-zA-Z_][a-zA-Z_0-9]{0,95}")


def _exception_details(error):
    """Select code metadata only. Never stringify exceptions or inspect local values."""
    details = {}
    name = type(error).__name__
    if type(name) is str and _NAME.fullmatch(name):
        details["exception_type"] = name
    if isinstance(error, sqlite3.Error):
        symbol = getattr(error, "sqlite_errorname", None)
        if type(symbol) is str and re.fullmatch("SQLITE_[A-Z0-9_]{1,64}", symbol):
            details["sqlite_errorname"] = symbol
    trace = error.__traceback__
    if trace is not None:
        while trace.tb_next is not None:
            trace = trace.tb_next
        frame = trace.tb_frame
        module = frame.f_globals.get("__name__")
        function = frame.f_code.co_name
        if (type(module) is str and re.fullmatch("[a-zA-Z_][a-zA-Z0-9_.]{0,127}", module)
                and _NAME.fullmatch(function) and type(trace.tb_lineno) is int):
            details["location"] = dict(module=module, function=function, line=trace.tb_lineno)
    return details


def _line(fields):
    # Reserve room for fallback=true and CRLF even when stderr translates newlines.
    def encode():
        return json.dumps(fields, ensure_ascii=True, separators=(",", ":")) + "\n"

    line = encode()
    while len(line) > 1000 and fields.get("message"):
        fields["message"] = fields["message"][:len(fields["message"]) // 2]
        line = encode()
    for key in ("location", "sqlite_errorname", "exception_type", "status", "method"):
        if len(line) <= 1000:
            break
        fields.pop(key, None)
        line = encode()
    return line


def _file_size(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return 0
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or path.is_junction():
        raise OSError("Unsafe application log")
    return info.st_size


class _Files(RotatingFileHandler):
    """Use stdlib rotation, measuring and appending exact bytes under the app lock."""

    def append_line(self, line):
        path = Path(self.baseFilename)
        path.parent.mkdir(mode=0o700, exist_ok=True)
        if path.parent.is_symlink() or path.parent.is_junction() or not path.parent.is_dir():
            raise OSError("Unsafe log directory")
        size = _file_size(path)
        for index in range(1, self.backupCount + 1):
            _file_size(path.with_suffix(f".log.{index}"))
        data = line.encode("ascii")
        # Reserve one byte to separate a partial record left by an earlier write.
        if size + len(data) + 1 > self.maxBytes:
            self.doRollover()
            size = 0
        # Opening per event also allows recovery when an operator repairs the directory.
        def private_open(filename, flags):
            return os.open(filename, flags | getattr(os, "O_NOFOLLOW", 0), 0o600)

        with open(path, "a+b", buffering=0, opener=private_open) as stream:
            if size:
                stream.seek(-1, os.SEEK_END)
                if stream.read(1) != b"\n":
                    data = b"\n" + data
            if stream.write(data) != len(data):
                raise OSError("Incomplete application log write")
            stream.flush()


# Unlike application files, stderr can be shared across applications and redirected.
_fallback_lock = RLock()
_partial_streams = WeakValueDictionary()
_proxy_failed = False
_clean_proxy_id = None


def _fallback(line):
    global _proxy_failed, _clean_proxy_id
    with _fallback_lock:
        stream = sys.stderr
        if stream is None:
            return False
        key = id(stream)
        text = line[:-2] + ',"fallback":true}\n'
        try:
            ref(stream)
        except TypeError:
            # Slotted proxies may not support weak references. After a failure
            # only the last successful proxy is known to end with a newline.
            trackable = False
        else:
            trackable = True
        if key in _partial_streams or (not trackable and _proxy_failed and key != _clean_proxy_id):
            text = "\n" + text
        try:
            if stream.write(text) != len(text):
                raise OSError("Incomplete diagnostic write")
            stream.flush()
        except Exception:
            if trackable:
                _partial_streams[key] = stream
            else:
                _proxy_failed = True
                _clean_proxy_id = None
            return False
        _partial_streams.pop(key, None)
        if not trackable:
            _clean_proxy_id = key
        return True


class Diagnostics:
    """One serialized writer, inactive until server preparation succeeds."""

    def __init__(self):
        self._lock = RLock()
        self._files = None

    @property
    def active(self):
        return self._files is not None

    def activate(self, settings):
        if settings.values["features"]["logging"]:
            options = settings.values["logging"]
            path = settings.data_dir / "logs" / "application.log"
            self._files = _Files(path, maxBytes=options["max_size_mb"] * 1024**2,
                                 backupCount=options["backup_count"], delay=True)
            self._files.setLevel(options["level"])

    def close(self):
        with self._lock:
            if self.active:
                self._files.close()
                self._files = None

    def debug(self, message):
        return self._message("DEBUG", message)

    def info(self, message):
        return self._message("INFO", message)

    def warning(self, message):
        return self._message("WARNING", message)

    def error(self, message):
        return self._message("ERROR", message)

    def critical(self, message):
        return self._message("CRITICAL", message)

    def _message(self, level, message):
        if type(message) is not str:
            return self._invalid()
        return self._emit(level, "app", "runtime", "message", message=message[:1000])

    def _invalid(self):
        return self._emit("ERROR", "logging", "validation", "failed")

    def event(self, level, operation, phase, result, *, error=None, status=None, write_outcome="none"):
        """Report one outcome, returning its reference only after successful delivery."""
        if (type(level) is not str or level not in _LEVELS
                or not all(type(v) is str and _LABEL.fullmatch(v) for v in (operation, phase, result))):
            return self._invalid()
        fields = {}
        if type(status) is int and 100 <= status <= 599:
            fields["status"] = status
        if type(write_outcome) is str and write_outcome in ("rolled_back", "committed", "unknown"):
            fields["write_outcome"] = write_outcome
        return self._emit(level, operation, phase, result, error=error, **fields)

    def _emit(self, level, operation, phase, result, *, error=None, write_outcome="none", **details):
        with self._lock:
            if not self.active or logging.getLevelName(level) < self._files.level:
                return None
            reference = generate_id()
            fields = dict(timestamp=utc_now().isoformat(), level=level, reference=reference,
                          operation=operation, phase=phase, result=result, write_outcome=write_outcome)
            try:
                # Another app's context can be pushed while the original request is active.
                if (has_request_context() and request_ctx.app.extensions.get("starter_diagnostics") is self
                        and request.method in _METHODS):
                    details["method"] = request.method
                if isinstance(error, BaseException):
                    details.update(_exception_details(error))
                line = _line(fields | details)
            except Exception:
                # A format failure must still preserve the required safe fields.
                line = json.JSONEncoder().encode(fields) + "\n"
                return reference if _fallback(line) else None
            try:
                self._files.append_line(line)
            except Exception:
                if not _fallback(line):
                    return None
            return reference
