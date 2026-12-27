"""Public diagnostic events, delivery and Flask's exception boundary."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
import io
import json
import re
import sqlite3
import sys
from unittest.mock import Mock

import pytest
from flask import abort, stream_template_string

from core import diagnostics, server
from core.bootstrap import create_app
from core.config import ConfigError, load_settings
from core.helpers import get_logger


def configured(directory, options=""):
    directory.mkdir(exist_ok=True)
    (directory / "settings.toml").write_text("[features]\nlogging=true\n[logging]\n" + options)
    return load_settings(data_dir=directory)


def events(directory):
    return [json.loads(line) for line in (directory / "logs/application.log").read_bytes().splitlines()]


@pytest.mark.parametrize("value", ['level="info"', "max_size_mb=true", "backup_count=0", "max_size_mb=101"])
def test_validate_even_when_disabled(tmp_path, value):
    (tmp_path / "settings.toml").write_text("[logging]\n" + value)
    with pytest.raises(ConfigError, match="logging"):
        load_settings(data_dir=tmp_path)
    assert not (tmp_path / "logs").exists()


def test_server_lifetime(tmp_path, monkeypatch):
    settings = configured(tmp_path)
    app = create_app(settings)
    instance = Mock()
    monkeypatch.setattr(server, "create_app", lambda _: app)
    monkeypatch.setattr(server, "create_server", lambda *args, **kwargs: instance)
    with pytest.raises(RuntimeError):
        get_logger()
    with app.app_context():
        assert get_logger().info("Preparing") is None
        assert not (tmp_path / "logs").exists()
        instance.run.side_effect = RuntimeError("private")
        with pytest.raises(RuntimeError, match="private"):
            server.run(settings)
        instance.close.assert_called_once()
        assert get_logger().error("Stopped") is None
    ready, failure = events(tmp_path)
    assert ready["result"] == "ready" and "method" not in ready
    assert failure["result"] == "failed" and failure["level"] == "ERROR"


@pytest.fixture
def serving():
    writers = []

    def start(settings):
        app = create_app(settings, register=lambda _: None)
        writer = app.extensions["starter_diagnostics"]
        writer.activate(settings)
        writers.append(writer)
        return app

    yield start
    for writer in writers:
        writer.close()


def test_error_boundary(tmp_path, serving, caplog):
    def register(app):
        @app.get("/private")
        def broken():
            raise RuntimeError("private")

        @app.get("/abort")
        def deliberate():
            abort(500)

        @app.get("/handled")
        def handled():
            raise ValueError("private")

        @app.errorhandler(ValueError)
        def handle(error):
            return "handled", 422

    app = serving(configured(tmp_path))
    register(app)
    client = app.test_client()
    response = client.get("/private?private", headers={"Authorization": "private"})
    record, = events(tmp_path)
    assert response.status_code == 500 and record["reference"] in response.text
    assert record["method"] == "GET" and record["status"] == 500
    assert record["location"]["function"] == "broken"
    assert "private" not in response.text + str(record) + caplog.text

    other = serving(configured(tmp_path / "other"))
    register(other)

    @other.errorhandler(500)
    def custom(error):
        nested = other.test_client().get("/missing")
        assert nested.status_code == 404 and "Reference" not in nested.text
        body = stream_template_string("{{ g.starter_error_reference|default('empty', true) }}")
        return body, 500, {"X-Custom": "ok"}

    client = other.test_client()
    with other.app_context():
        failure = client.get("/private")
        assert failure.headers["X-Custom"] == "ok"
        custom_event, = events(tmp_path / "other")
        assert failure.text == custom_event["reference"] != record["reference"]
        assert client.get("/abort").text == "empty"
    assert client.get("/handled").status_code == 422
    assert events(tmp_path / "other") == [custom_event]
    assert events(tmp_path) == [record]
    assert not caplog.records

    filtered = serving(configured(tmp_path / "filtered", 'level="CRITICAL"'))
    register(filtered)
    assert "Reference" not in filtered.test_client().get("/private").text
    assert not caplog.records and not (tmp_path / "filtered/logs").exists()
    disabled = serving(load_settings(data_dir=tmp_path / "disabled"))
    register(disabled)
    assert "Reference" not in disabled.test_client().get("/private").text
    assert "RuntimeError" in caplog.text and not (tmp_path / "disabled/logs").exists()


def test_secondary_failure_preserves_the_original_report(tmp_path, serving, caplog, capsys):
    def request_failure(app):
        @app.get("/broken")
        def broken():
            raise ValueError("primary marker")

        @app.after_request
        def finalize(response):
            app.logger.warning("application callback")
            raise RuntimeError("secondary marker")

        return app.test_client().get("/broken")

    response = request_failure(serving(configured(tmp_path)))
    record, = events(tmp_path)
    assert response.status_code == 500 and record["reference"] in response.text
    assert record["exception_type"] == "ValueError"
    assert caplog.messages == ["application callback"]
    assert "marker" not in capsys.readouterr().err

    caplog.clear()
    request_failure(serving(configured(tmp_path / "filtered", 'level="CRITICAL"')))
    assert caplog.messages == ["application callback"]
    request_failure(serving(load_settings(data_dir=tmp_path / "disabled")))
    assert "primary marker" in caplog.text and "secondary marker" in caplog.text


def test_method_belongs_to_the_emitting_application(tmp_path, serving):
    first = serving(configured(tmp_path / "first"))
    second = serving(configured(tmp_path / "second"))

    @second.get("/read")
    def read():
        return get_logger().info("Read")

    @first.post("/save")
    def save():
        get_logger().info("Start")
        with second.app_context():
            get_logger().info("Background")
            assert second.test_client().get("/read").status_code == 200
        return get_logger().info("Finish")

    assert first.test_client().post("/save").status_code == 200
    before, after = events(tmp_path / "first")
    background, nested = events(tmp_path / "second")
    assert (before["message"], before["method"]) == ("Start", "POST")
    assert background["message"] == "Background" and "method" not in background
    assert (nested["message"], nested["method"]) == ("Read", "GET")
    assert (after["message"], after["method"]) == ("Finish", "POST")


def test_error_references_in_shared_app_context(tmp_path, serving):
    from jinja2 import DictLoader

    app = serving(configured(tmp_path))

    @app.get("/broken")
    def broken():
        raise RuntimeError("private")

    with app.app_context():
        client = app.test_client()
        failed = client.get("/broken")
        missing = client.get("/missing")
        app.jinja_loader = DictLoader({})
        app.jinja_env.cache.clear()
        fallback = client.get("/missing")

    dispatch, render = events(tmp_path)
    assert failed.status_code == 500 and dispatch["reference"] in failed.text
    assert missing.status_code == 404 and "Reference" not in missing.text
    assert fallback.status_code == 404 and render["reference"] in fallback.text
    assert dispatch["reference"] != render["reference"]
    assert (dispatch["operation"], render["operation"]) == ("request", "error_page")


def test_handled_failure_and_validation(tmp_path, serving):
    app = serving(configured(tmp_path))
    with app.app_context(), sqlite3.connect(":memory:") as db:
        assert get_logger().debug("Skipped") is None
        try:
            db.execute("INSERT INTO private VALUES (1)")
        except sqlite3.Error as error:
            db.rollback()
            ref = get_logger().event("ERROR", "save", "database", "failed", error=error,
                                     status=503, write_outcome="rolled_back")
        get_logger().event("WARNING", "bad private", [], {}, error=object())
        get_logger().event("INFO", "save", "file", "done", error=object(), status=True, write_outcome=[])
    failure, invalid, done = events(tmp_path)
    assert re.fullmatch("[0-9a-f]{32}", ref) and failure["reference"] == ref
    assert failure["sqlite_errorname"] == "SQLITE_ERROR" and failure["exception_type"] == "OperationalError"
    assert failure["write_outcome"] == "rolled_back" and failure["status"] == 503
    assert invalid["operation"] == "logging" and invalid["level"] == "ERROR"
    assert done["write_outcome"] == "none" and "status" not in done and "exception_type" not in done
    assert "private" not in str(events(tmp_path))


def test_threads_rotation_and_restart(tmp_path, serving):
    logs = tmp_path / "logs"
    logs.mkdir()
    (logs / "application.log.1").write_text("surplus")
    (logs / "other").touch()
    refs = []
    for _ in range(2):
        app = serving(configured(tmp_path))

        @app.get("/record")
        def record():
            return get_logger().info("α\n" * 90)

        def read(_):
            return app.test_client().get("/record").text

        with ThreadPoolExecutor(max_workers=4) as pool:
            refs.extend(pool.map(read, range(1300)))
        app.extensions["starter_diagnostics"].close()
    assert sorted(p.name for p in logs.iterdir()) == ["application.log", "application.log.1", "application.log.2", "other"]
    actual = []
    for suffix in (".2", ".1", ""):
        data = (logs / ("application.log" + suffix)).read_bytes()
        assert len(data) <= 1024**2
        for line in data.splitlines(keepends=True):
            assert line.endswith(b"\n") and len(line) < 1024 and line.isascii()
            actual.append(json.loads(line)["reference"])
    assert sorted(refs) == sorted(actual) and len(set(actual)) == len(refs)
    with serving(configured(tmp_path)).app_context():
        ref = get_logger().info("α\n" * 1000)
    assert events(tmp_path)[-1]["reference"] == ref and (logs / "other").exists()


def test_sink_failures_after_commit(tmp_path, serving, monkeypatch):
    app = serving(configured(tmp_path))
    log = tmp_path / "logs/application.log"
    log.parent.mkdir()
    log.mkdir()
    stderr = io.StringIO()
    monkeypatch.setattr(sys, "stderr", stderr)
    with app.app_context(), sqlite3.connect(":memory:") as db:
        db.execute("CREATE TABLE private(value)")
        db.execute("INSERT INTO private VALUES (1)")
        db.commit()
        ref = get_logger().event("ERROR", "save", "notify", "failed", write_outcome="committed")
        record = json.loads(stderr.getvalue())
        assert record["fallback"] and record["reference"] == ref and record["write_outcome"] == "committed"
        log.rmdir()
        log.write_bytes(b"x" * 1024**2)
        with monkeypatch.context() as patch:
            patch.setattr(diagnostics._Files, "doRollover", Mock(side_effect=OSError("private")))
            ref = get_logger().warning("A" * 2000)
            line = stderr.getvalue().splitlines(keepends=True)[-1]
            assert len(line) < 1024 and json.loads(line)["reference"] == ref
            stderr.close()
            assert get_logger().critical("Delivery failed") is None
        assert db.execute("SELECT * FROM private").fetchall() == [(1,)]
        assert get_logger().info("Recovered") == events(tmp_path)[0]["reference"]


def test_reject_linked_rotated_file(tmp_path, serving, monkeypatch):
    app = serving(configured(tmp_path))
    logs = tmp_path / "logs"
    logs.mkdir()
    target = tmp_path / "other"
    target.write_text("unchanged")
    (logs / "application.log.2").hardlink_to(target)
    monkeypatch.setattr(sys, "stderr", io.StringIO())
    with app.app_context():
        ref = get_logger().warning("Link")
    assert json.loads(sys.stderr.getvalue())["reference"] == ref
    assert target.read_text() == "unchanged" and not (logs / "application.log").exists()


@pytest.mark.parametrize("restart", [False, True])
def test_short_write_recovery(tmp_path, serving, monkeypatch, restart):
    settings = configured(tmp_path)
    app = serving(settings)
    log = tmp_path / "logs/application.log"
    stderr = io.StringIO()
    monkeypatch.setattr(sys, "stderr", stderr)

    def short_write(data):
        with log.open("ab") as file:
            return file.write(data[:12])

    with app.app_context(), monkeypatch.context() as patch:
        stream = Mock()
        stream.write.side_effect = short_write
        patch.setattr(diagnostics, "open", Mock(return_value=nullcontext(stream)), raising=False)
        failed = get_logger().critical("Constant")
        assert json.loads(stderr.getvalue())["reference"] == failed
    partial = log.read_bytes()
    assert len(partial) == 12
    if restart:
        app.extensions["starter_diagnostics"].close()
        app = serving(settings)
    with app.app_context():
        recovered = get_logger().info("Recovered")
    prefix, record = log.read_bytes().splitlines()
    assert prefix == partial and json.loads(record)["reference"] == recovered


@pytest.mark.parametrize("raise_after_prefix", [False, True])
def test_partial_stderr_recovery(tmp_path, serving, monkeypatch, raise_after_prefix):
    class Partial(io.StringIO):
        def write(self, text):
            if self.tell():
                return super().write(text)
            count = super().write(text[:17])
            if raise_after_prefix:
                raise OSError("Interrupted")
            return count

    first, second = (serving(configured(tmp_path / name)) for name in ("first", "second"))
    for folder in tmp_path.iterdir():
        (folder / "logs").touch()
    stream = Partial()
    monkeypatch.setattr(sys, "stderr", stream)
    with first.app_context():
        assert get_logger().error("Interrupted") is None
        assert len(stream.getvalue()) == 17
        with monkeypatch.context() as patch:
            patch.setattr(sys, "stderr", io.StringIO())
            ref = get_logger().error("Redirected")
            assert sys.stderr.getvalue().startswith("{") and json.loads(sys.stderr.getvalue())["reference"] == ref
    with second.app_context():
        ref = get_logger().error("Recovered")
        prefix, record = stream.getvalue().splitlines()
        assert len(prefix) == 17 and json.loads(record)["reference"] == ref
        (tmp_path / "second/logs").unlink()
        assert get_logger().info("Back on disk") == events(tmp_path / "second")[0]["reference"]


def test_format_and_flush_failures(tmp_path, serving, monkeypatch):
    app = serving(configured(tmp_path))
    stderr = io.StringIO()
    monkeypatch.setattr(sys, "stderr", stderr)
    with app.app_context():
        with monkeypatch.context() as patch:
            patch.setattr(diagnostics, "_line", Mock(side_effect=ValueError("private")))
            ref = get_logger().error("Constant")
            assert json.loads(stderr.getvalue())["reference"] == ref
        stream = Mock()
        monkeypatch.setattr(diagnostics, "open", Mock(return_value=nullcontext(stream)),
                            raising=False)
        stream.write.side_effect = len
        stream.flush.side_effect = OSError("private")
        assert get_logger().error("Constant") == json.loads(stderr.getvalue().splitlines()[-1])["reference"]
        assert len(stderr.getvalue().splitlines()) == 2 and "private" not in stderr.getvalue()


def test_error_template_failure_keeps_primary_event(tmp_path, serving, monkeypatch):
    from jinja2 import DictLoader

    app = serving(configured(tmp_path))
    app.jinja_loader = DictLoader({"starter_error.html": "{{ 1 / 0 }}"})
    writes = []

    @app.post("/save")
    def save():
        writes.append(1)
        raise RuntimeError("private")

    client = app.test_client()
    failed = client.post("/save")
    event, = events(tmp_path)
    assert failed.status_code == 500 and writes == [1]
    assert event["exception_type"] == "RuntimeError" and event["reference"] in failed.text
    assert "private" not in failed.text and "trying again" in failed.text
    missing = client.post("/missing")
    _, render = events(tmp_path)
    assert missing.status_code == 404 and render["reference"] in missing.text
    assert (render["operation"], render["phase"], render["result"]) == ("error_page", "render", "failed")
    assert render["status"] == 404 and render["write_outcome"] == "unknown"
    assert render["level"] == "ERROR" and render["exception_type"] == "ZeroDivisionError"

    report = Mock(return_value=None)
    monkeypatch.setattr(app.extensions["starter_diagnostics"], "event", report)
    assert "Reference" not in client.post("/save").text
    report.assert_called_once()
    report.side_effect = RuntimeError("private")
    response = client.get("/missing")
    assert response.status_code == 404 and "private" not in response.text and "Reference" not in response.text
