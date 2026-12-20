import pytest
from fastapi.testclient import TestClient

from src.main import app
from src.organization_representatives import router as representatives_router


client = TestClient(app)


class FakeCursor:
    def __init__(self, rows=None, raise_error=False):
        self.rows = rows or []
        self.raise_error = raise_error
        self.executed_query = None
        self.closed = False

    def execute(self, query, params):
        self.executed_query = (query, params)

        if self.raise_error:
            raise Exception("Database query failed")

    def fetchall(self):
        return self.rows

    def close(self):
        self.closed = True


class FakeConnection:
    def __init__(self, rows=None, raise_error=False):
        self.fake_cursor = FakeCursor(rows, raise_error)
        self.closed = False

    def cursor(self):
        return self.fake_cursor

    def close(self):
        self.closed = True


def test_get_organization_representatives_success(monkeypatch):
    # Explicitly test PostgreSQL mode using a fake database connection.
    monkeypatch.setenv("USE_MOCK_DATA", "false")

    rows = [
        (
            "SID-001",
            "John Smith",
            "123 Main Street, San Ramon, 94583",
            "john@example.com",
            "+1-925-555-0101",
        ),
        (
            "SID-002",
            "Sarah Johnson",
            "456 Park Avenue, Dublin, 94568",
            "sarah@example.com",
            "+1-925-555-0102",
        ),
    ]

    connection = FakeConnection(rows)

    monkeypatch.setattr(
        representatives_router,
        "get_db_connection",
        lambda: connection,
    )

    response = client.post(
        "/organizations/representatives",
        json={"org_id": "ORG-001"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["org_id"] == "ORG-001"
    assert data["total_representatives"] == 2
    assert len(data["representatives"]) == 2

    representative = data["representatives"][0]

    assert representative["user_id"] == "SID-001"
    assert representative["full_name"] == "John Smith"
    assert representative["email"] == "john@example.com"
    assert representative["contact_number"] == "+1-925-555-0101"
    assert "user_role" not in representative

    # Verify parameterized SQL execution.
    assert connection.fake_cursor.executed_query[1] == ("ORG-001",)
    assert connection.closed
    assert connection.fake_cursor.closed


def test_mock_data_returns_expected_representatives(monkeypatch):
    monkeypatch.setenv("USE_MOCK_DATA", "true")

    response = client.post(
        "/organizations/representatives",
        json={"org_id": "ORG-001"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["org_id"] == "ORG-001"
    assert data["total_representatives"] == 2
    assert len(data["representatives"]) == 2
    assert data["representatives"][0]["full_name"] == "John Smith"
    assert data["representatives"][1]["full_name"] == "Sarah Johnson"


def test_mock_data_handles_missing_address(monkeypatch):
    monkeypatch.setenv("USE_MOCK_DATA", "true")

    response = client.post(
        "/organizations/representatives",
        json={"org_id": "ORG-002"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_representatives"] == 1
    assert data["representatives"][0]["full_name"] == "Michael Brown"
    assert data["representatives"][0]["address"] == "Chicago, 60601"


def test_no_representatives_found(monkeypatch):
    monkeypatch.setenv("USE_MOCK_DATA", "true")

    response = client.post(
        "/organizations/representatives",
        json={"org_id": "ORG-999"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["org_id"] == "ORG-999"
    assert data["total_representatives"] == 0
    assert data["representatives"] == []


def test_empty_org_id_returns_validation_error():
    response = client.post(
        "/organizations/representatives",
        json={"org_id": "   "},
    )

    assert response.status_code == 422


def test_missing_org_id_returns_validation_error():
    response = client.post(
        "/organizations/representatives",
        json={},
    )

    assert response.status_code == 422


def test_database_connection_failure(monkeypatch):
    monkeypatch.setenv("USE_MOCK_DATA", "false")

    monkeypatch.setattr(
        representatives_router,
        "get_db_connection",
        lambda: None,
    )

    response = client.post(
        "/organizations/representatives",
        json={"org_id": "ORG-001"},
    )

    assert response.status_code == 500
    assert response.json()["detail"] == "Database connection failed"


def test_database_query_failure(monkeypatch):
    monkeypatch.setenv("USE_MOCK_DATA", "false")

    connection = FakeConnection(raise_error=True)

    monkeypatch.setattr(
        representatives_router,
        "get_db_connection",
        lambda: connection,
    )

    response = client.post(
        "/organizations/representatives",
        json={"org_id": "ORG-001"},
    )

    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Failed to retrieve organization representatives"
    )

    assert connection.closed
    assert connection.fake_cursor.closed