"""Tests for the Organization Representatives Lambda (Issue #773)."""

import base64
import json
from pathlib import Path

import pytest

from src.organization_representatives import lambda_function as api
from src.organization_representatives.lambda_function import (
    build_address,
    build_representatives,
    lambda_handler,
)


COLUMNS = (
    "user_id",
    "full_name",
    "addr_ln1",
    "addr_ln2",
    "addr_ln3",
    "city_name",
    "zip_code",
    "primary_email_address",
    "primary_phone_number",
)

JOHN = ("SID-00-000-000-000-000-001", "John Smith", "123 Main Street", None, None, "San Ramon", "94583", "john@example.com", "+1-925-555-0101")
SARAH = ("SID-00-000-000-000-000-002", "Sarah Johnson", "456 Park Avenue", None, None, "Dublin", "94568", "sarah@example.com", "+1-925-555-0102")


class FakeCursor:
    """Minimal DB-API cursor that records the executed query."""

    def __init__(self, connection):
        self.connection = connection
        self.description = [(name,) for name in COLUMNS]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.connection.cursor_closed = True
        return False

    def execute(self, query, params):
        if self.connection.error:
            raise self.connection.error
        self.connection.query = query
        self.connection.params = params

    def fetchall(self):
        return list(self.connection.rows)


class FakeConnection:
    """Minimal DB-API connection returning fixed rows."""

    def __init__(self, rows=(), error=None):
        self.rows = rows
        self.error = error
        self.query = None
        self.params = None
        self.closed = False
        self.cursor_closed = False

    def cursor(self):
        return FakeCursor(self)

    def close(self):
        self.closed = True


@pytest.fixture
def fake_db(monkeypatch):
    """Replace the database connection with a fake returning the given rows."""

    def install(rows=(), error=None):
        connection = FakeConnection(rows, error)
        monkeypatch.setattr(api, "_db_connection", lambda: connection)
        return connection

    return install


def invoke(event):
    """Call the handler and decode the JSON body."""
    response = lambda_handler(event, None)
    return response["statusCode"], json.loads(response["body"]), response


def test_issue_example_response(fake_db):
    """The issue's sample payload returns the documented response shape."""
    fake_db([SARAH, JOHN])

    status, body, response = invoke({"org_id": "ORG-001"})

    assert status == 200
    assert response["headers"]["Content-Type"] == "application/json"
    assert body == {
        "org_id": "ORG-001",
        "total_representatives": 2,
        "representatives": [
            {
                "user_id": "SID-00-000-000-000-000-001",
                "full_name": "John Smith",
                "address": "123 Main Street, San Ramon, 94583",
                "email": "john@example.com",
                "contact_number": "+1-925-555-0101",
            },
            {
                "user_id": "SID-00-000-000-000-000-002",
                "full_name": "Sarah Johnson",
                "address": "456 Park Avenue, Dublin, 94568",
                "email": "sarah@example.com",
                "contact_number": "+1-925-555-0102",
            },
        ],
    }


def test_query_is_parameterized_and_connection_closed(fake_db):
    """org_id is bound as a parameter, never interpolated, and resources are released."""
    connection = fake_db([JOHN])
    malicious = "ORG-001' OR '1'='1"

    status, _, _ = invoke({"org_id": malicious})

    assert status == 200
    assert connection.params == (malicious,)
    query_text = repr(connection.query)
    assert malicious not in query_text
    assert "INNER JOIN" in query_text and "uom.org_id = %s" in query_text
    assert connection.cursor_closed and connection.closed


def test_api_gateway_string_body(fake_db):
    """A JSON string body from API Gateway is parsed."""
    fake_db([JOHN])

    status, body, _ = invoke({"body": json.dumps({"org_id": "ORG-001"})})

    assert status == 200
    assert body["total_representatives"] == 1


def test_api_gateway_base64_body(fake_db):
    """A base64-encoded API Gateway body is decoded."""
    fake_db([JOHN])
    encoded = base64.b64encode(json.dumps({"org_id": "ORG-001"}).encode()).decode()

    status, body, _ = invoke({"body": encoded, "isBase64Encoded": True})

    assert status == 200
    assert body["org_id"] == "ORG-001"


def test_org_id_is_trimmed(fake_db):
    """Surrounding whitespace is removed before querying."""
    connection = fake_db([])

    status, body, _ = invoke({"org_id": "  ORG-001  "})

    assert status == 200
    assert connection.params == ("ORG-001",)
    assert body["org_id"] == "ORG-001"


def test_no_representatives_returns_empty_list(fake_db):
    """An organization without representatives returns 200 with an empty list."""
    fake_db([])

    status, body, _ = invoke({"org_id": "ORG-404"})

    assert status == 200
    assert body == {"org_id": "ORG-404", "total_representatives": 0, "representatives": []}


def test_duplicate_mappings_are_removed(fake_db):
    """A user mapped more than once appears once and is counted once."""
    fake_db([JOHN, SARAH, JOHN, JOHN])

    _, body, _ = invoke({"org_id": "ORG-001"})

    assert body["total_representatives"] == 2
    assert [rep["user_id"] for rep in body["representatives"]] == [JOHN[0], SARAH[0]]


def test_only_required_fields_are_returned(fake_db):
    """Each representative has exactly the five documented fields."""
    fake_db([JOHN])

    _, body, _ = invoke({"org_id": "ORG-001"})

    assert set(body["representatives"][0]) == {"user_id", "full_name", "address", "email", "contact_number"}


@pytest.mark.parametrize(
    "parts, expected",
    [
        (("1 Main St", "Apt 2", "Floor 3", "Austin", "73301"), "1 Main St, Apt 2, Floor 3, Austin, 73301"),
        (("1 Main St", None, None, "Austin", "73301"), "1 Main St, Austin, 73301"),
        (("  1 Main St ", "   ", "", "Austin", None), "1 Main St, Austin"),
        ((None, None, None, None, "73301"), "73301"),
        ((None, None, None, None, None), None),
        (("", " ", "\t", None, ""), None),
        (("1 Main St", None, None, "Austin", 73301), "1 Main St, Austin, 73301"),
    ],
)
def test_build_address(parts, expected):
    """NULL and blank components are skipped without stray commas."""
    assert build_address(parts) == expected


def test_null_contact_fields_become_null():
    """Missing or blank name, email and phone are returned as null."""
    rows = [dict(zip(COLUMNS, ("SID-1", "  ", None, None, None, None, None, "", None)))]

    assert build_representatives(rows) == [
        {"user_id": "SID-1", "full_name": None, "address": None, "email": None, "contact_number": None}
    ]


def test_sorting_by_name_then_user_id():
    """Names sort case-insensitively, user ID breaks ties, and missing names go last."""
    rows = [
        dict(zip(COLUMNS, (user_id, name, None, None, None, None, None, None, None)))
        for user_id, name in [("SID-4", None), ("SID-3", "bob"), ("SID-2", "Alice"), ("SID-1", "Bob")]
    ]

    assert [rep["user_id"] for rep in build_representatives(rows)] == ["SID-2", "SID-1", "SID-3", "SID-4"]


def test_rows_without_user_id_are_skipped():
    """Rows with a NULL or blank user_id are not returned."""
    rows = [dict(zip(COLUMNS, (user_id, "Name", None, None, None, None, None, None, None))) for user_id in (None, " ", "SID-1")]

    assert [rep["user_id"] for rep in build_representatives(rows)] == ["SID-1"]


@pytest.mark.parametrize(
    "event, message",
    [
        ({}, "org_id is required"),
        ({"org_id": None}, "org_id is required"),
        ({"org_id": ""}, "org_id must be a non-empty string"),
        ({"org_id": "   "}, "org_id must be a non-empty string"),
        ({"org_id": 1}, "org_id must be a string"),
        ({"org_id": ["ORG-001"]}, "org_id must be a string"),
        ({"org_id": "X" * 256}, "org_id must be at most 255 characters"),
        ({"body": "{not json"}, "request body must be valid JSON"),
        ({"body": "[1, 2]"}, "request body must be an object"),
        ({"body": "not-base64!", "isBase64Encoded": True}, "request body is not valid base64-encoded UTF-8"),
        ({"body": json.dumps({})}, "org_id is required"),
        ("ORG-001", "event must be an object"),
    ],
)
def test_invalid_input_returns_400(fake_db, event, message):
    """Missing or invalid input returns 400 without touching the database."""
    connection = fake_db([JOHN])

    status, body, _ = invoke(event)

    assert status == 400
    assert body == {"error": message}
    assert connection.query is None


def test_database_error_returns_generic_500(fake_db):
    """A database failure returns 500 without leaking details and still closes the connection."""
    connection = fake_db(error=RuntimeError("password authentication failed for user secret_user"))

    status, body, _ = invoke({"org_id": "ORG-001"})

    assert status == 500
    assert body == {"error": "Internal server error"}
    assert connection.closed


def test_connection_failure_returns_generic_500(monkeypatch):
    """A failure to connect returns 500 without leaking details."""

    def fail():
        raise RuntimeError("could not connect to server at db.internal")

    monkeypatch.setattr(api, "_db_connection", fail)

    status, body, _ = invoke({"org_id": "ORG-001"})

    assert status == 500
    assert body == {"error": "Internal server error"}


def test_missing_db_configuration_returns_generic_500(monkeypatch):
    """Missing database environment variables return 500, not a KeyError message."""
    for name in ("DB_HOST", "DB_NAME", "DB_USER", "DB_PASSWORD"):
        monkeypatch.delenv(name, raising=False)

    status, body, _ = invoke({"org_id": "ORG-001"})

    assert status == 500
    assert body == {"error": "Internal server error"}


def test_invalid_schema_is_rejected(fake_db, monkeypatch):
    """An unsafe DB_SCHEMA value is rejected before any query runs."""
    connection = fake_db([JOHN])
    monkeypatch.setenv("DB_SCHEMA", "public; DROP TABLE users")

    status, body, _ = invoke({"org_id": "ORG-001"})

    assert status == 500
    assert body == {"error": "Internal server error"}
    assert connection.query is None


def test_error_logs_do_not_leak_details(fake_db, caplog):
    """Failure logs carry the error class and SQLSTATE only, never driver text or parameters."""

    class UndefinedTable(Exception):
        pgcode = "42P01"

    fake_db(error=UndefinedTable('relation "x" does not exist; user=secret_user host=db.internal'))

    with caplog.at_level("INFO"):
        status, _, _ = invoke({"org_id": "ORG-PARAM-VALUE"})

    assert status == 500
    assert "UndefinedTable (SQLSTATE 42P01)" in caplog.text
    for leaked in ("secret_user", "db.internal", "ORG-PARAM-VALUE", "does not exist", "Traceback"):
        assert leaked not in caplog.text


def test_missing_settings_logged_by_name_only(monkeypatch, caplog):
    """Configuration errors name the missing variables without logging any values."""
    monkeypatch.setenv("DB_HOST", "secret-host.internal")
    monkeypatch.setenv("DB_NAME", "secret_db")
    monkeypatch.setenv("DB_USER", "secret_user")
    monkeypatch.delenv("DB_PASSWORD", raising=False)

    with caplog.at_level("INFO"):
        status, body, _ = invoke({"org_id": "ORG-001"})

    assert status == 500 and body == {"error": "Internal server error"}
    assert "Missing database settings: DB_PASSWORD" in caplog.text
    for leaked in ("secret-host.internal", "secret_db", "secret_user"):
        assert leaked not in caplog.text


def test_invalid_connect_timeout_returns_500(monkeypatch):
    """A non-numeric DB_CONNECT_TIMEOUT is a configuration error."""
    for name in ("DB_HOST", "DB_NAME", "DB_USER", "DB_PASSWORD"):
        monkeypatch.setenv(name, "x")
    monkeypatch.setenv("DB_CONNECT_TIMEOUT", "soon")

    status, body, _ = invoke({"org_id": "ORG-001"})

    assert status == 500 and body == {"error": "Internal server error"}


def test_success_logs_contain_no_contact_details(fake_db, caplog):
    """Successful requests log the org_id and count, not representative details."""
    fake_db([JOHN])

    with caplog.at_level("INFO"):
        invoke({"org_id": "ORG-001"})

    assert "Returned 1 representatives for org_id='ORG-001'" in caplog.text
    for value in JOHN:
        if value:
            assert value not in caplog.text


def test_db_connection_is_read_only_and_uses_environment(monkeypatch):
    """The real connection factory reads settings from the environment and opens a read-only session."""
    calls = {}

    class Connection:
        def set_session(self, **kwargs):
            calls["session"] = kwargs

    def connect(**kwargs):
        calls["connect"] = kwargs
        return Connection()

    for name, value in {"DB_HOST": "h", "DB_NAME": "n", "DB_USER": "u", "DB_PASSWORD": "p"}.items():
        monkeypatch.setenv(name, value)
    for name in ("DB_PORT", "DB_SSLMODE", "DB_CONNECT_TIMEOUT"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(api.psycopg2, "connect", connect)

    api._db_connection()

    assert calls["connect"] == {
        "host": "h", "port": "5432", "database": "n", "user": "u", "password": "p",
        "sslmode": "require", "connect_timeout": 10,
    }
    assert calls["session"] == {"readonly": True, "autocommit": True}


def test_db_connection_closed_if_session_setup_fails(monkeypatch):
    """A connection is closed if it cannot be switched to a read-only session."""
    state = {"closed": False}

    class Connection:
        def set_session(self, **kwargs):
            raise RuntimeError("unsupported")

        def close(self):
            state["closed"] = True

    for name in ("DB_HOST", "DB_NAME", "DB_USER", "DB_PASSWORD"):
        monkeypatch.setenv(name, "x")
    monkeypatch.setattr(api.psycopg2, "connect", lambda **kwargs: Connection())

    with pytest.raises(RuntimeError):
        api._db_connection()
    assert state["closed"]


def test_sample_events(fake_db):
    """The documented sample payloads produce the expected status codes."""
    path = Path(api.__file__).with_name("sample_events.json")
    events = json.loads(path.read_text())
    expected = {
        "valid_direct_invocation": 200,
        "valid_api_gateway": 200,
        "unknown_organization": 200,
        "missing_org_id": 400,
        "blank_org_id": 400,
        "non_string_org_id": 400,
        "malformed_body": 400,
    }
    fake_db([JOHN])

    assert {name: lambda_handler(event, None)["statusCode"] for name, event in events.items()} == expected


def test_custom_schema_is_used(fake_db, monkeypatch):
    """DB_SCHEMA selects the schema for both tables."""
    connection = fake_db([])
    monkeypatch.setenv("DB_SCHEMA", "local_test")

    invoke({"org_id": "ORG-001"})

    query_text = repr(connection.query)
    assert "local_test" in query_text and "virginia_dev_saayam_rdbms" not in query_text
