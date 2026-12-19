"""Local database and API tests for issue #773."""

import json
import sqlite3

import pytest

from src.organization_representative.lambda_function import lambda_handler


@pytest.fixture
def local_db(tmp_path, monkeypatch):
    path = tmp_path / "representatives.sqlite3"
    connection = sqlite3.connect(path)
    connection.executescript(
        """
        CREATE TABLE user_org_map (org_id TEXT, user_id TEXT, user_role TEXT);
        CREATE TABLE users (
            user_id TEXT PRIMARY KEY, full_name TEXT, addr_ln1 TEXT,
            addr_ln2 TEXT, addr_ln3 TEXT, city_name TEXT, zip_code TEXT,
            primary_email_address TEXT, primary_phone_number TEXT
        );
        INSERT INTO users VALUES
            ('SID-001', 'John Smith', '123 Main Street', NULL, ' ', 'San Ramon', '94583', 'john@example.com', '+1-925-555-0101'),
            ('SID-002', 'Sarah Johnson', NULL, NULL, NULL, NULL, NULL, 'sarah@example.com', NULL),
            ('SID-003', 'Other User', '456 Park Avenue', NULL, NULL, 'Dublin', '94568', 'other@example.com', '555-0103');
        INSERT INTO user_org_map VALUES
            ('ORG-001', 'SID-001', 'representative'),
            ('ORG-001', 'SID-001', 'admin'),
            ('ORG-001', 'SID-002', 'representative'),
            ('ORG-002', 'SID-003', 'representative');
        """
    )
    connection.commit()
    connection.close()
    monkeypatch.setenv("SQLITE_DB_PATH", str(path))
    return path


def body(response):
    return json.loads(response["body"])


def test_returns_distinct_representatives_with_only_required_fields(local_db):
    response = lambda_handler({"body": json.dumps({"org_id": "ORG-001"})}, None)
    assert response["statusCode"] == 200
    assert body(response) == {
        "org_id": "ORG-001",
        "total_representatives": 2,
        "representatives": [
            {
                "user_id": "SID-001", "full_name": "John Smith",
                "address": "123 Main Street, San Ramon, 94583",
                "email": "john@example.com", "contact_number": "+1-925-555-0101",
            },
            {
                "user_id": "SID-002", "full_name": "Sarah Johnson",
                "address": "", "email": "sarah@example.com", "contact_number": None,
            },
        ],
    }


def test_other_and_unknown_organizations(local_db):
    other = body(lambda_handler({"org_id": "ORG-002"}, None))
    missing = body(lambda_handler({"org_id": "ORG-999"}, None))
    assert [user["user_id"] for user in other["representatives"]] == ["SID-003"]
    assert missing == {"org_id": "ORG-999", "total_representatives": 0, "representatives": []}


def test_org_id_is_bound_as_query_parameter(local_db):
    response = lambda_handler({"org_id": "ORG-001' OR 1=1 --"}, None)
    assert body(response)["representatives"] == []


@pytest.mark.parametrize("event", [
    {}, {"org_id": None}, {"org_id": "  "}, {"org_id": 123},
    {"body": "not JSON"}, {"body": "[]"}, None,
])
def test_invalid_input_returns_400_without_db(local_db, event):
    response = lambda_handler(event, None)
    assert response["statusCode"] == 400
    assert "error" in body(response)


def test_database_error_is_logged_and_not_exposed(monkeypatch, caplog):
    monkeypatch.setenv("SQLITE_DB_PATH", "/nonexistent/path/data.sqlite3")
    response = lambda_handler({"org_id": "ORG-001"}, None)
    assert response["statusCode"] == 500
    assert body(response) == {"error": "Unable to retrieve organization representatives"}
    assert "Failed to retrieve representatives" in caplog.text
