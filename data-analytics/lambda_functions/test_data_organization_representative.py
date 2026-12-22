"""
Unit tests for data_organization_representative.py (issue #773).

Mocks the DB layer the same way data-engineering/tests/test_organization_analytics.py
does (see that file's own header comment): no real Postgres reachable in
CI, so psycopg2.connect is replaced with a fake cursor whose fetchall()
result is set per test. For validation that the actual SQL (the
CONCAT_WS/NULLIF address handling and the DISTINCT de-duplication) behaves
correctly against a real database, see
data-analytics/testing/issue_773_organization_representative_verification.md,
which runs this same module against a local Postgres instance.
"""
import json

import pytest

import data_organization_representative as api


class FakeCursor:
    def __init__(self, rows=None):
        self._rows = rows or []
        self.queries = []

    def execute(self, query, params=None):
        self.queries.append((query, params))

    def fetchall(self):
        return self._rows

    def close(self):
        pass


class FakeConnection:
    def __init__(self, cursor):
        self._cursor = cursor

    def cursor(self):
        return self._cursor

    def close(self):
        pass


def event_for(payload):
    return {"body": json.dumps(payload)}


def test_missing_org_id_is_400():
    result = api.lambda_handler(event_for(api.SAMPLE_PAYLOADS["missing_org_id"]), None)
    assert result["statusCode"] == 400
    assert "org_id" in json.loads(result["body"])["error"]


def test_blank_org_id_is_400():
    result = api.lambda_handler(event_for(api.SAMPLE_PAYLOADS["blank_org_id"]), None)
    assert result["statusCode"] == 400


def test_wrong_type_org_id_is_400():
    result = api.lambda_handler(event_for(api.SAMPLE_PAYLOADS["wrong_type_org_id"]), None)
    assert result["statusCode"] == 400


def test_empty_body_is_400():
    result = api.lambda_handler({"body": None}, None)
    assert result["statusCode"] == 400


def test_valid_org_id_returns_representatives(monkeypatch):
    rows = [
        ("SID-001", "John Smith", "123 Main Street, San Ramon, 94583", "john.smith@example.com", "+1-925-555-0101"),
        ("SID-002", "Sarah Johnson", "456 Oak Ave, San Ramon, 94583", "sarah.johnson@example.com", "+1-925-555-0102"),
    ]
    fake_cursor = FakeCursor(rows)
    monkeypatch.setattr(api.psycopg2, "connect", lambda **kwargs: FakeConnection(fake_cursor))
    monkeypatch.setattr(api, "get_db_config", lambda: {})

    result = api.lambda_handler(event_for(api.SAMPLE_PAYLOADS["valid"]), None)
    body = json.loads(result["body"])

    assert result["statusCode"] == 200
    assert body["org_id"] == "ORG-001"
    assert body["total_representatives"] == 2
    assert body["representatives"][0] == {
        "user_id": "SID-001",
        "full_name": "John Smith",
        "address": "123 Main Street, San Ramon, 94583",
        "email": "john.smith@example.com",
        "contact_number": "+1-925-555-0101",
    }
    # the query is parameterized, not string-formatted -- confirms org_id
    # never gets concatenated directly into the SQL text
    query, params = fake_cursor.queries[0]
    assert params == ("ORG-001",)
    assert "ORG-001" not in query


def test_unknown_org_id_returns_empty_list_not_an_error(monkeypatch):
    fake_cursor = FakeCursor(rows=[])
    monkeypatch.setattr(api.psycopg2, "connect", lambda **kwargs: FakeConnection(fake_cursor))
    monkeypatch.setattr(api, "get_db_config", lambda: {})

    result = api.lambda_handler(event_for(api.SAMPLE_PAYLOADS["unknown_org_id"]), None)
    body = json.loads(result["body"])

    assert result["statusCode"] == 200
    assert body["total_representatives"] == 0
    assert body["representatives"] == []


def test_db_exception_is_500_and_never_leaks_org_id(monkeypatch, caplog):
    def boom(**kwargs):
        raise RuntimeError("connection refused")

    monkeypatch.setattr(api.psycopg2, "connect", boom)
    monkeypatch.setattr(api, "get_db_config", lambda: {})

    result = api.lambda_handler(event_for({"org_id": "ORG-SECRET-001"}), None)

    assert result["statusCode"] == 500
    assert json.loads(result["body"]) == {"error": "Internal server error"}
    assert "ORG-SECRET-001" not in caplog.text
