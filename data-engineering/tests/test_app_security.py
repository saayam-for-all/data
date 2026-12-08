"""Regression tests for the Flask debug-mode finding (issues #745 and #746).

src.app creates its tables on import, so every test first points it at an
in-memory SQLite database. No server is started: Werkzeug's run_simple is
mocked to record how it would have been called.
"""
import importlib
import json
import os
import re
import runpy
import sqlite3
import sys
from pathlib import Path
from unittest import mock

import pytest
from flask.cli import cli as flask_cli

from src import config
from src.translation import lang_detection

INFRASTRUCTURE = Path(__file__).resolve().parents[1] / "infrastructure"


def sqlite_connection():
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.execute("ATTACH DATABASE ':memory:' AS proposed_saayam")
    return conn


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch):
    monkeypatch.setattr(config, "SQLALCHEMY_DATABASE_URI", "sqlite://")
    monkeypatch.setattr(config, "SQLALCHEMY_ENGINE_OPTIONS",
                        {"creator": sqlite_connection}, raising=False)
    # Simulate an inherited debug setting, and undo anything Flask adds to os.environ
    with mock.patch.dict(os.environ, {"FLASK_DEBUG": "1"}):
        os.environ.pop("FLASK_RUN_FROM_CLI", None)
        sys.modules.pop("src.app", None)
        yield
        sys.modules.pop("src.app", None)


@pytest.fixture
def app():
    return importlib.import_module("src.app").app


def dockerfile_env_and_command():
    text = (INFRASTRUCTURE / "Dockerfile").read_text()
    env = dict(re.findall(r"^ENV (\w+)=(\S+)", text, re.MULTILINE))
    command = json.loads(re.search(r"^CMD (\[.*\])", text, re.MULTILINE).group(1))
    return env, command


def test_import_disables_debug_and_starts_no_server():
    with mock.patch("werkzeug.serving.run_simple") as run_simple:
        app = importlib.import_module("src.app").app

    assert app.debug is False
    run_simple.assert_not_called()


def test_direct_startup_disables_debugger_and_reloader():
    with mock.patch("werkzeug.serving.run_simple") as run_simple:
        runpy.run_module("src.app", run_name="__main__")

    run_simple.assert_called_once()
    host, port, app = run_simple.call_args.args
    assert (host, port) == ("127.0.0.1", 5000)
    assert app.debug is False
    assert run_simple.call_args.kwargs["use_debugger"] is False
    assert run_simple.call_args.kwargs["use_reloader"] is False


def test_container_command_overrides_inherited_debug_settings():
    env, command = dockerfile_env_and_command()
    assert env["FLASK_DEBUG"] == "0"
    assert command[0] == "flask"
    # Runtime overrides that would turn debugging on without the explicit CLI flags
    env.update(FLASK_DEBUG="1", FLASK_RUN_DEBUGGER="1", FLASK_RUN_RELOAD="1")

    with mock.patch.dict(os.environ, env), mock.patch("flask.cli.run_simple") as run_simple:
        flask_cli.main(args=command[1:], standalone_mode=False)

    run_simple.assert_called_once()
    host, port, app = run_simple.call_args.args
    assert (host, port) == ("0.0.0.0", 5000)
    assert app.debug is False
    assert run_simple.call_args.kwargs["use_debugger"] is False
    assert run_simple.call_args.kwargs["use_reloader"] is False


def test_deployment_files_disable_debug():
    env, _ = dockerfile_env_and_command()
    compose = (INFRASTRUCTURE / "docker-compose.yml").read_text()
    deployment = (INFRASTRUCTURE / "deployment.yaml").read_text()

    # Compose environment entries override the image, so both values must agree with it.
    # Anchored to whole lines so that a commented-out entry does not count.
    for name in ("FLASK_APP", "FLASK_DEBUG"):
        assert re.search(rf"^\s*- {name}={re.escape(env[name])}$", compose, re.MULTILINE)
    assert re.search(r'name: FLASK_DEBUG\s+value: "0"', deployment)


def test_unhandled_error_does_not_expose_traceback(app):
    with mock.patch.object(lang_detection, "detect",
                           side_effect=RuntimeError("internal-detail")):
        response = app.test_client().post("/api/translate", json={"content": "Hola"})

    assert response.status_code == 500
    body = response.get_data(as_text=True)
    assert "internal-detail" not in body
    assert "Traceback" not in body


def test_home(app):
    response = app.test_client().get("/")

    assert response.status_code == 200
    assert response.get_json() == "Service is running"


@pytest.mark.parametrize("previous_request, is_fraud, reason", [
    (None, False, "Request is Valid"),
    ("2026-01-01 11:29:00", False, "Request is Valid"),
    ("2026-01-01 11:50:00", True, "Already requested within last 30 mins"),
], ids=["no-earlier-request", "outside-window", "inside-window"])
def test_check_fraud(app, previous_request, is_fraud, reason):
    db = app.extensions["sqlalchemy"]
    with app.app_context():
        db.session.execute(db.text(
            "CREATE TABLE proposed_saayam.request "
            "(request_user_id TEXT, submission_date TIMESTAMP)"))
        if previous_request:
            db.session.execute(
                db.text("INSERT INTO proposed_saayam.request VALUES ('user-1', :at)"),
                {"at": previous_request})
        db.session.commit()

    response = app.test_client().post("/api/check_fraud", json={
        "user_id": "user-1", "request_date": "2026-01-01 12:00:00"})

    assert response.status_code == 200
    assert response.get_json() == {"is_fraud": is_fraud, "reason": reason}
    with app.app_context():
        recorded = db.session.execute(db.text(
            "SELECT COUNT(*) FROM proposed_saayam.fraud_requests")).scalar()
    assert recorded == int(is_fraud)


def test_translate(app):
    with mock.patch.object(lang_detection, "detect", return_value="es"), \
            mock.patch.object(lang_detection, "GoogleTranslator") as translator:
        translator.return_value.translate.return_value = "Hello"
        response = app.test_client().post("/api/translate", json={"content": "Hola"})

    assert response.status_code == 200
    assert response.get_json() == {"original": "Hola", "translated": "Hello"}
    translator.assert_called_once_with(source="es", target="en")


def test_translate_without_content(app):
    response = app.test_client().post("/api/translate", json={})

    assert response.status_code == 400
    assert response.get_json() == {"error": "No content provided"}
