"""Return the representatives of an organization (Issue #773).

The frontend sends an org_id; the API returns the users mapped to that
organization in user_org_map, with their name, address, email and contact
number from users.

Authentication and authorization are enforced by API Gateway, as for the other
Lambdas in this repository. Logs contain only org_id, counts, error classes and
SQLSTATE codes: never contact details, credentials, SQL text or driver messages.
"""

import base64
import binascii
import json
import logging
import os
import re
from contextlib import closing
from typing import Any, Callable, Iterable, Optional

try:
    import psycopg2
    from psycopg2 import sql
except ImportError:  # pragma: no cover - optional in local unit tests
    psycopg2 = None
    sql = None


logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

DEFAULT_SCHEMA = "virginia_dev_saayam_rdbms"
ORG_ID_MAX_LENGTH = 255
ADDRESS_COLUMNS = ("addr_ln1", "addr_ln2", "addr_ln3", "city_name", "zip_code")
RESULT_COLUMNS = (
    "user_id",
    "full_name",
    *ADDRESS_COLUMNS,
    "primary_email_address",
    "primary_phone_number",
)
SCHEMA_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
INTERNAL_ERROR = "Internal server error"

QUERY_TEMPLATE = """
    SELECT DISTINCT
        u.user_id,
        u.full_name,
        u.addr_ln1,
        u.addr_ln2,
        u.addr_ln3,
        u.city_name,
        u.zip_code,
        u.primary_email_address,
        u.primary_phone_number
    FROM {schema}.user_org_map AS uom
    INNER JOIN {schema}.users AS u
        ON uom.user_id = u.user_id
    WHERE uom.org_id = %s
    ORDER BY u.full_name, u.user_id
"""

ConnectionFactory = Callable[[], Any]
REQUIRED_DB_SETTINGS = ("DB_HOST", "DB_NAME", "DB_USER", "DB_PASSWORD")


class DatabaseConfigurationError(RuntimeError):
    """Raised when database settings are missing or invalid; messages never contain values."""


def _response(status_code: int, body: dict[str, Any]) -> dict[str, Any]:
    """Build an API Gateway-compatible response."""
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
        },
        "body": json.dumps(body),
    }


def _parse_body(event: Any) -> dict[str, Any]:
    """Parse an API Gateway event body, or a direct invocation, into a dictionary."""
    if not isinstance(event, dict):
        raise ValueError("event must be an object")
    raw_body = event.get("body")
    if raw_body is None:
        return event
    if isinstance(raw_body, str):
        if event.get("isBase64Encoded"):
            try:
                raw_body = base64.b64decode(raw_body, validate=True).decode("utf-8")
            except (binascii.Error, UnicodeDecodeError) as error:
                raise ValueError("request body is not valid base64-encoded UTF-8") from error
        try:
            parsed = json.loads(raw_body)
        except json.JSONDecodeError as error:
            raise ValueError("request body must be valid JSON") from error
    else:
        parsed = raw_body
    if not isinstance(parsed, dict):
        raise ValueError("request body must be an object")
    return parsed


def validate_org_id(body: dict[str, Any]) -> str:
    """Return the trimmed org_id, or raise ValueError if it is missing or invalid."""
    if "org_id" not in body or body["org_id"] is None:
        raise ValueError("org_id is required")
    org_id = body["org_id"]
    if not isinstance(org_id, str):
        raise ValueError("org_id must be a string")
    org_id = org_id.strip()
    if not org_id:
        raise ValueError("org_id must be a non-empty string")
    if len(org_id) > ORG_ID_MAX_LENGTH:
        raise ValueError(f"org_id must be at most {ORG_ID_MAX_LENGTH} characters")
    return org_id


def _clean_text(value: Any) -> Optional[str]:
    """Return a trimmed string, or None for NULL and whitespace-only values."""
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def build_address(parts: Iterable[Any]) -> Optional[str]:
    """Join address components with ", ", skipping NULL and blank components."""
    cleaned = [text for text in (_clean_text(part) for part in parts) if text]
    return ", ".join(cleaned) if cleaned else None


def _sort_key(representative: dict[str, Any]) -> tuple[bool, str, str]:
    """Sort by full name (case-insensitive, missing names last), then user ID."""
    name = representative["full_name"]
    return (name is None, (name or "").casefold(), representative["user_id"])


def build_representatives(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert query rows into unique, sorted representative records."""
    representatives: dict[str, dict[str, Any]] = {}
    for row in rows:
        user_id = _clean_text(row.get("user_id"))
        if user_id is None or user_id in representatives:
            continue
        representatives[user_id] = {
            "user_id": user_id,
            "full_name": _clean_text(row.get("full_name")),
            "address": build_address(row.get(column) for column in ADDRESS_COLUMNS),
            "email": _clean_text(row.get("primary_email_address")),
            "contact_number": _clean_text(row.get("primary_phone_number")),
        }
    return sorted(representatives.values(), key=_sort_key)


def build_body(org_id: str, representatives: list[dict[str, Any]]) -> dict[str, Any]:
    """Build the response body for an organization's representatives."""
    return {
        "org_id": org_id,
        "total_representatives": len(representatives),
        "representatives": representatives,
    }


def _schema_name() -> str:
    """Return the configured database schema, rejecting unsafe identifiers."""
    schema = os.getenv("DB_SCHEMA", DEFAULT_SCHEMA)
    if not SCHEMA_PATTERN.match(schema):
        raise DatabaseConfigurationError("DB_SCHEMA is not a valid schema name")
    return schema


def _db_settings() -> dict[str, Any]:
    """Read database settings from environment variables."""
    missing = [name for name in REQUIRED_DB_SETTINGS if not os.environ.get(name)]
    if missing:
        raise DatabaseConfigurationError(f"Missing database settings: {', '.join(missing)}")
    try:
        connect_timeout = int(os.environ.get("DB_CONNECT_TIMEOUT", "10"))
    except ValueError:
        raise DatabaseConfigurationError("DB_CONNECT_TIMEOUT must be an integer") from None
    return {
        "host": os.environ["DB_HOST"],
        "port": os.environ.get("DB_PORT", "5432"),
        "database": os.environ["DB_NAME"],
        "user": os.environ["DB_USER"],
        "password": os.environ["DB_PASSWORD"],
        "sslmode": os.environ.get("DB_SSLMODE", "require"),
        "connect_timeout": connect_timeout,
    }


def _db_connection() -> Any:
    """Create a read-only PostgreSQL connection from environment variables."""
    if psycopg2 is None:
        raise DatabaseConfigurationError("psycopg2 is not installed")
    connection = psycopg2.connect(**_db_settings())
    try:
        connection.set_session(readonly=True, autocommit=True)
    except Exception:
        connection.close()
        raise
    return connection


def _build_query(schema: str) -> Any:
    """Compose the representatives query with a safely quoted schema name."""
    if sql is None:
        raise DatabaseConfigurationError("psycopg2 is not installed")
    return sql.SQL(QUERY_TEMPLATE).format(schema=sql.Identifier(schema))


def fetch_representative_rows(
    org_id: str,
    connection_factory: Optional[ConnectionFactory] = None,
) -> list[dict[str, Any]]:
    """Run the parameterized representatives query and return rows as dictionaries."""
    query = _build_query(_schema_name())
    connect = connection_factory or _db_connection
    with closing(connect()) as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, (org_id,))
            columns = [description[0] for description in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]


def get_representatives(
    org_id: str,
    connection_factory: Optional[ConnectionFactory] = None,
) -> dict[str, Any]:
    """Return the response body for the representatives of org_id."""
    rows = fetch_representative_rows(org_id, connection_factory)
    representatives = build_representatives(rows)
    if len(representatives) != len(rows):
        logger.warning(
            "Dropped %d duplicate or invalid representative rows for org_id=%r",
            len(rows) - len(representatives),
            org_id,
        )
    return build_body(org_id, representatives)


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """Handle an Organization Representatives request."""
    try:
        org_id = validate_org_id(_parse_body(event))
    except ValueError as error:
        logger.info("Rejected organization representatives request: %s", error)
        return _response(400, {"error": str(error)})

    try:
        body = get_representatives(org_id)
    except DatabaseConfigurationError as error:
        logger.error("Organization representatives configuration error: %s", error)
        return _response(500, {"error": INTERNAL_ERROR})
    except Exception as error:
        logger.error(
            "Organization representatives query failed: %s (SQLSTATE %s)",
            type(error).__name__,
            getattr(error, "pgcode", None) or "n/a",
        )
        return _response(500, {"error": INTERNAL_ERROR})

    logger.info(
        "Returned %d representatives for org_id=%r",
        body["total_representatives"],
        org_id,
    )
    return _response(200, body)


if __name__ == "__main__":
    print(json.dumps(json.loads(lambda_handler({"org_id": "ORG-001"}, None)["body"]), indent=2))
