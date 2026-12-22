"""Tests for the Organization Representatives API (issue #773).

Run from data-engineering/:
    python -m pytest tests/test_data_organization_representative.py -v

The unit tests mock the database connection. The integration tests run the real
query against the local seed in infrastructure/db/init and are skipped unless
RUN_DB_TESTS=1 and the DB_* variables point at that local database.
"""
import json
import os

import psycopg2
import pytest

from src.data_organization_representative import lambda_function as api

PAYLOADS_PATH = os.path.join(
    os.path.dirname(__file__), "fixtures", "data_organization_representative", "sample_payloads.json"
)
with open(PAYLOADS_PATH, encoding="utf-8") as handle:
    PAYLOADS = json.load(handle)
VALID = [p for p in PAYLOADS if p["status"] == 200]
INVALID = [p for p in PAYLOADS if p["status"] == 400]

FIELDS = ["user_id", "full_name", "address", "email", "contact_number"]
JOHN = {
    "user_id": "SID-00-000-000-000-000-001",
    "full_name": "John Smith",
    "address": "123 Main Street, San Ramon, 94583",
    "email": "john@example.com",
    "contact_number": "+1-925-555-0101",
}
SARAH = {
    "user_id": "SID-00-000-000-000-000-002",
    "full_name": "Sarah Johnson",
    "address": "456 Park Avenue, Dublin, 94568",
    "email": "sarah@example.com",
    "contact_number": "+1-925-555-0102",
}

needs_db = pytest.mark.skipif(
    os.environ.get("RUN_DB_TESTS") != "1", reason="set RUN_DB_TESTS=1 with a local seeded database"
)


def name_of(payload):
    return payload["name"]


class FakeCursor:
    def __init__(self, rows, error=None):
        self.rows, self.error, self.queries = rows, error, []

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False

    def execute(self, query, params=None):
        self.queries.append((query, params))
        if self.error:
            raise self.error

    def fetchall(self):
        return self.rows


class FakeConnection:
    def __init__(self, rows=(), error=None):
        self.fake_cursor = FakeCursor(list(rows), error)
        self.closed = False

    def cursor(self, cursor_factory=None):
        return self.fake_cursor

    def close(self):
        self.closed = True


@pytest.fixture
def connect(monkeypatch):
    """Replace the database connection with a fake one and return it."""

    def _connect(rows=(), error=None):
        connection = FakeConnection(rows, error)
        monkeypatch.setattr(api, "get_db_connection", lambda: connection)
        return connection

    return _connect


def call(event):
    response = api.lambda_handler(event, None)
    return response["statusCode"], json.loads(response["body"])


# --- Unit tests (no database) ---


def test_response_matches_the_issue(connect):
    connection = connect([JOHN, SARAH])

    assert call({"org_id": "ORG-001"}) == (
        200,
        {"org_id": "ORG-001", "total_representatives": 2, "representatives": [JOHN, SARAH]},
    )
    assert connection.closed


@pytest.mark.parametrize("payload", VALID, ids=name_of)
def test_org_id_is_passed_as_a_query_parameter(connect, payload):
    connection = connect()
    status, body = call(payload["event"])

    query, params = connection.fake_cursor.queries[0]
    assert status == 200
    assert params == (body["org_id"],)
    assert body["org_id"] == body["org_id"].strip()
    assert body["org_id"] not in query


def test_no_representatives_returns_empty_list(connect):
    connect([])

    assert call({"org_id": "ORG-999"}) == (
        200,
        {"org_id": "ORG-999", "total_representatives": 0, "representatives": []},
    )


@pytest.mark.parametrize("payload", INVALID, ids=name_of)
def test_invalid_input_returns_400_without_touching_the_database(monkeypatch, payload):
    monkeypatch.setattr(api, "get_db_connection", lambda: pytest.fail("connected to the database"))

    assert call(payload["event"]) == (400, {"error": payload["error"]})


def test_org_id_longer_than_the_column_returns_400():
    status, body = call({"org_id": "A" * 256})

    assert status == 400
    assert "at most 255" in body["error"]


@pytest.mark.parametrize("event", [None, [], "ORG-001"])
def test_event_that_is_not_an_object_returns_400(event):
    assert call(event) == (400, {"error": "Request body must be a JSON object"})


def test_query_failure_returns_500_logs_and_closes(connect, caplog):
    connection = connect(error=psycopg2.OperationalError("secret-host refused"))

    assert call({"org_id": "ORG-001"}) == (500, {"error": "Internal server error"})
    assert "Failed to fetch representatives for org_id=ORG-001" in caplog.text
    assert connection.closed


def test_connection_failure_returns_500(monkeypatch):
    def refuse():
        raise psycopg2.OperationalError("connection refused")

    monkeypatch.setattr(api, "get_db_connection", refuse)

    assert call({"org_id": "ORG-001"}) == (500, {"error": "Internal server error"})


def test_contact_details_are_not_logged(connect, caplog):
    connect([JOHN])
    with caplog.at_level("INFO"):
        call({"org_id": "ORG-001"})

    assert "representatives=1" in caplog.text
    for field in ("full_name", "address", "email", "contact_number"):
        assert JOHN[field] not in caplog.text


def test_response_has_json_and_cors_headers(connect):
    connect()
    headers = api.lambda_handler({"org_id": "ORG-001"}, None)["headers"]

    assert headers == {"Content-Type": "application/json", "Access-Control-Allow-Origin": "*"}


def test_invalid_schema_name_is_rejected(connect, monkeypatch):
    connection = connect()
    monkeypatch.setenv("DB_SCHEMA", "public; DROP TABLE users")

    assert call({"org_id": "ORG-001"})[0] == 500
    assert connection.fake_cursor.queries == []


# --- Integration tests (local Postgres with the seed data) ---


@needs_db
@pytest.mark.parametrize("payload", VALID, ids=name_of)
def test_db_totals(payload):
    status, body = call(payload["event"])

    assert status == 200
    assert body["total_representatives"] == len(body["representatives"]) == payload["total"]
    for representative in body["representatives"]:
        assert list(representative) == FIELDS


@needs_db
def test_db_response_matches_the_issue():
    assert call({"org_id": "ORG-001"})[1]["representatives"] == [JOHN, SARAH]


@needs_db
def test_db_null_and_blank_fields():
    rows = {r["full_name"]: r for r in call({"org_id": "ORG-002"})[1]["representatives"]}

    assert list(rows) == ["Alex Rivera", "Maya Chen", "Omar Haddad"]
    assert rows["Alex Rivera"]["address"] == "789 Oak Road, 94550"
    assert rows["Maya Chen"]["address"] is None
    assert rows["Maya Chen"]["contact_number"] is None
    assert rows["Omar Haddad"]["address"] == "12 Lake Drive, Suite 4, Building B, Pleasanton, 94566"
    assert rows["Omar Haddad"]["email"] is None


@needs_db
def test_db_duplicate_mapping_is_returned_once():
    assert call({"org_id": "ORG-003"})[1]["representatives"] == [JOHN]
