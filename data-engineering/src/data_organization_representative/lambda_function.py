"""Organization Representatives API: data_Organization_representative (issue #773).

The frontend passes the org_id of the organization the user clicked on. The API
returns every user mapped to it in user_org_map, with contact details from users.

Request body (a JSON string from API Gateway, or an object):
    {"org_id": "ORG-001"}

Response 200:
    {"org_id", "total_representatives", "representatives": [
        {"user_id", "full_name", "address", "email", "contact_number"}, ...]}
    An organization with no representatives returns 0 and an empty list.
Errors: 400 for missing or invalid input, 500 on an unexpected failure,
    both with {"error": "..."}.

Database connection:
    DB_HOST set -> DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD (local testing)
    otherwise   -> credentials from SSM, like the other deployed Lambdas
    DB_SCHEMA overrides the schema name in both cases.

Names, addresses, email addresses and phone numbers are never logged.
"""
import json
import logging
import os
import re
from typing import Any

import psycopg2
from psycopg2.extras import RealDictCursor

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

DEFAULT_SCHEMA = "virginia_dev_saayam_rdbms"
SSM_CREDENTIALS_PATH = "/dev/saayam/db/Virginia/Analytics/user"
CONNECT_TIMEOUT_SECONDS = 10

ORG_ID_MAX_LENGTH = 255  # user_org_map.org_id is varchar(255)
ORG_ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")

# DISTINCT removes repeated mappings of the same user. CONCAT_WS skips NULLs;
# NULLIF makes it skip blank strings too, and turns an empty address into NULL.
REPRESENTATIVES_QUERY = """
    SELECT DISTINCT
        u.user_id,
        u.full_name,
        NULLIF(CONCAT_WS(', ',
            NULLIF(TRIM(u.addr_ln1), ''),
            NULLIF(TRIM(u.addr_ln2), ''),
            NULLIF(TRIM(u.addr_ln3), ''),
            NULLIF(TRIM(u.city_name), ''),
            NULLIF(TRIM(u.zip_code), '')
        ), '') AS address,
        u.primary_email_address AS email,
        u.primary_phone_number AS contact_number
    FROM {schema}.user_org_map uom
    INNER JOIN {schema}.users u
        ON uom.user_id = u.user_id
    WHERE uom.org_id = %s
    ORDER BY u.full_name, u.user_id;
"""


def build_response(status_code: int, body: dict[str, Any]) -> dict[str, Any]:
    """Build an API Gateway-compatible response."""
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
        },
        "body": json.dumps(body),
    }


def parse_body(event: Any) -> dict[str, Any]:
    """Return the request payload from an API Gateway event or a direct invocation."""
    if not isinstance(event, dict):
        raise ValueError("Request body must be a JSON object")
    body = event["body"] if "body" in event else event
    if isinstance(body, str) and body.strip():
        try:
            body = json.loads(body)
        except json.JSONDecodeError as error:
            raise ValueError("Request body must be valid JSON") from error
    if body is None or body == "" or (isinstance(body, str) and not body.strip()):
        return {}
    if not isinstance(body, dict):
        raise ValueError("Request body must be a JSON object")
    return body


def validate_org_id(body: dict[str, Any]) -> str:
    """Return the trimmed org_id, or raise ValueError if it is missing or invalid."""
    org_id = body.get("org_id")
    if org_id is None or (isinstance(org_id, str) and not org_id.strip()):
        raise ValueError("Missing required field: org_id")
    if not isinstance(org_id, str):
        raise ValueError("org_id must be a string")
    org_id = org_id.strip()
    if len(org_id) > ORG_ID_MAX_LENGTH:
        raise ValueError(f"org_id must be at most {ORG_ID_MAX_LENGTH} characters")
    if not ORG_ID_PATTERN.fullmatch(org_id):
        raise ValueError(
            "org_id may contain only letters, numbers, hyphens and underscores"
        )
    return org_id


def get_schema() -> str:
    """Return the schema name, checked because it is formatted into the query."""
    schema = os.environ.get("DB_SCHEMA", DEFAULT_SCHEMA)
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", schema):
        raise RuntimeError("Invalid DB_SCHEMA")
    return schema


def get_db_connection():
    """Connect with DB_* environment variables if set, otherwise SSM credentials."""
    if os.environ.get("DB_HOST"):
        return psycopg2.connect(
            host=os.environ["DB_HOST"],
            port=os.environ.get("DB_PORT", "5432"),
            database=os.environ["DB_NAME"],
            user=os.environ["DB_USER"],
            password=os.environ["DB_PASSWORD"],
            connect_timeout=CONNECT_TIMEOUT_SECONDS,
        )

    # Imported here so local runs don't need AWS packages or access.
    from aws_lambda_powertools.utilities import parameters

    creds = json.loads(
        parameters.get_parameter(SSM_CREDENTIALS_PATH, decrypt=True, max_age=3600)
    )
    return psycopg2.connect(
        host=creds["HOST"],
        port=creds["PORT"],
        database=creds["DATABASE NAME"],
        user=creds["USERNAME"],
        password=creds["PASSWORD"],
        sslmode="require",
        connect_timeout=CONNECT_TIMEOUT_SECONDS,
    )


def fetch_representatives(connection, org_id: str) -> list[dict[str, Any]]:
    """Return the representatives mapped to an organization, ordered by name."""
    query = REPRESENTATIVES_QUERY.format(schema=get_schema())
    with connection.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(query, (org_id,))
        return [dict(row) for row in cursor.fetchall()]


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """Handle an Organization Representatives request."""
    try:
        org_id = validate_org_id(parse_body(event))
    except ValueError as error:
        logger.warning("Invalid request: %s", error)
        return build_response(400, {"error": str(error)})

    connection = None
    try:
        connection = get_db_connection()
        representatives = fetch_representatives(connection, org_id)
        logger.info("org_id=%s representatives=%d", org_id, len(representatives))
        return build_response(
            200,
            {
                "org_id": org_id,
                "total_representatives": len(representatives),
                "representatives": representatives,
            },
        )
    except Exception:  # details go to the log only, never to the caller
        logger.exception("Failed to fetch representatives for org_id=%s", org_id)
        return build_response(500, {"error": "Internal server error"})
    finally:
        if connection is not None:
            connection.close()
