"""PostgreSQL integration tests for the Organization Representatives Lambda (Issue #773).

Opt-in: set RUN_PG_INTEGRATION=1. The tests create a throwaway PostgreSQL
cluster with initdb (found on PATH or in PG_BIN), listening on localhost only,
load synthetic data from fixtures/organization_representatives_seed.sql, and
delete the cluster afterwards. They never connect to a shared database.
"""

import json
import os
import shutil
import socket
import subprocess
import tempfile
from pathlib import Path

import pytest

from src.organization_representatives import lambda_function as api

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_PG_INTEGRATION") != "1",
    reason="set RUN_PG_INTEGRATION=1 to run PostgreSQL integration tests",
)

SEED = Path(__file__).parent / "fixtures" / "organization_representatives_seed.sql"
DB_NAME = "representatives_test"
DB_USER = "representatives_test"


def _pg_tool(name: str) -> str:
    """Locate a PostgreSQL binary in PG_BIN or on PATH."""
    pg_bin = os.getenv("PG_BIN")
    path = str(Path(pg_bin) / name) if pg_bin else shutil.which(name)
    if not path or not Path(path).exists():
        pytest.fail(f"{name} not found; install PostgreSQL or set PG_BIN")
    return path


def _free_port() -> int:
    """Return an unused localhost TCP port."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture(scope="module")
def postgres():
    """Start a throwaway PostgreSQL cluster seeded with synthetic data."""
    workdir = Path(tempfile.mkdtemp(prefix="reps773_"))
    data_dir = workdir / "data"
    port = _free_port()
    run = lambda *args: subprocess.run(args, check=True, capture_output=True, text=True)
    run(_pg_tool("initdb"), "-D", str(data_dir), "-A", "trust", "-U", DB_USER, "--no-locale", "-E", "UTF8")
    options = f"-p {port} -c listen_addresses=127.0.0.1 -c unix_socket_directories=''"
    run(_pg_tool("pg_ctl"), "-D", str(data_dir), "-o", options, "-l", str(workdir / "postgres.log"), "-w", "start")
    try:
        connect = ("-h", "127.0.0.1", "-p", str(port), "-U", DB_USER)
        run(_pg_tool("createdb"), *connect, DB_NAME)
        run(_pg_tool("psql"), *connect, "-d", DB_NAME, "-q", "-v", "ON_ERROR_STOP=1", "-f", str(SEED))
        yield {
            "DB_HOST": "127.0.0.1",
            "DB_PORT": str(port),
            "DB_NAME": DB_NAME,
            "DB_USER": DB_USER,
            "DB_PASSWORD": "unused-local-trust-auth",
            "DB_SSLMODE": "disable",
        }
    finally:
        subprocess.run([_pg_tool("pg_ctl"), "-D", str(data_dir), "-m", "fast", "stop"], capture_output=True)
        shutil.rmtree(workdir, ignore_errors=True)


@pytest.fixture
def db_env(postgres, monkeypatch):
    """Point the Lambda at the throwaway cluster."""
    for name, value in postgres.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("DB_SCHEMA", raising=False)
    return postgres


def invoke(event):
    """Call the handler and decode the JSON body."""
    response = api.lambda_handler(event, None)
    return response["statusCode"], json.loads(response["body"])


def test_issue_example(db_env):
    """ORG-001 returns exactly the response documented in issue #773."""
    assert invoke({"org_id": "ORG-001"}) == (200, {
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
    })


def test_null_blank_fields_ties_and_missing_names(db_env):
    """Blank address parts are skipped, name ties sort by user_id, missing names sort last."""
    status, body = invoke({"body": json.dumps({"org_id": "ORG-002"})})

    assert status == 200
    assert body["total_representatives"] == 4
    assert [(rep["user_id"][-3:], rep["full_name"], rep["address"]) for rep in body["representatives"]] == [
        ("003", "Alex Kim", "9 Oak Rd, Pleasanton"),
        ("004", "Alex Kim", None),
        ("005", "Priya Patel", "1 Elm St, Suite 200, Building B, Fremont, 94536"),
        ("006", None, "Austin"),
    ]


def test_duplicate_mappings_return_one_user(db_env):
    """Three mappings of the same user return one representative."""
    status, body = invoke({"org_id": "ORG-DUP"})

    assert status == 200
    assert body["total_representatives"] == 1
    assert [rep["user_id"] for rep in body["representatives"]] == ["SID-00-000-000-000-000-005"]


def test_only_required_fields_returned(db_env):
    """Other user columns (gender, dob, user_role) never appear in the response."""
    _, body = invoke({"org_id": "ORG-002"})

    for rep in body["representatives"]:
        assert set(rep) == {"user_id", "full_name", "address", "email", "contact_number"}


@pytest.mark.parametrize("org_id", ["ORG-999", "ORG-ORPHAN", "ORG-001' OR '1'='1", "org-001"])
def test_no_match_returns_empty_list(db_env, org_id):
    """Unknown orgs, orphan mappings, injection attempts and wrong case return an empty list."""
    assert invoke({"org_id": org_id}) == (200, {"org_id": org_id, "total_representatives": 0, "representatives": []})


@pytest.mark.parametrize(
    "event, message",
    [
        ({}, "org_id is required"),
        ({"org_id": "  "}, "org_id must be a non-empty string"),
        ({"org_id": 1}, "org_id must be a string"),
        ({"body": "{bad"}, "request body must be valid JSON"),
    ],
)
def test_invalid_input_returns_400(db_env, event, message):
    """Invalid input is rejected before querying."""
    assert invoke(event) == (400, {"error": message})


def test_missing_schema_returns_generic_500(db_env, monkeypatch):
    """A query failure returns a generic 500."""
    monkeypatch.setenv("DB_SCHEMA", "missing_schema")

    assert invoke({"org_id": "ORG-001"}) == (500, {"error": "Internal server error"})


def test_unreachable_server_returns_generic_500(db_env, monkeypatch):
    """A connection failure returns a generic 500."""
    monkeypatch.setenv("DB_PORT", str(_free_port()))
    monkeypatch.setenv("DB_CONNECT_TIMEOUT", "2")

    assert invoke({"org_id": "ORG-001"}) == (500, {"error": "Internal server error"})


def test_session_is_read_only(db_env):
    """The Lambda's connection cannot modify data."""
    import psycopg2

    connection = api._db_connection()
    try:
        with connection.cursor() as cursor:
            with pytest.raises(psycopg2.errors.ReadOnlySqlTransaction):
                cursor.execute("DELETE FROM virginia_dev_saayam_rdbms.user_org_map")
            cursor.execute("SELECT count(*) FROM virginia_dev_saayam_rdbms.user_org_map")
            assert cursor.fetchone() == (10,)
    finally:
        connection.close()
