"""Return the users associated with an organization (issue #773)."""

import json
import logging
import os
from contextlib import closing
from typing import Any

logger = logging.getLogger(__name__)

QUERY = """
    SELECT DISTINCT u.user_id, u.full_name, u.addr_ln1, u.addr_ln2,
           u.addr_ln3, u.city_name, u.zip_code,
           u.primary_email_address, u.primary_phone_number
    FROM user_org_map AS uom
    INNER JOIN users AS u ON u.user_id = uom.user_id
    WHERE uom.org_id = {placeholder}
    ORDER BY u.full_name, u.user_id
"""


def _response(status_code: int, body: dict[str, Any]) -> dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json", "Access-Control-Allow-Origin": "*"},
        "body": json.dumps(body),
    }


def _org_id(event: Any) -> str:
    if not isinstance(event, dict):
        raise ValueError("request must be an object")
    body = event.get("body", event)
    if isinstance(body, str):
        try:
            body = json.loads(body)
        except json.JSONDecodeError as error:
            raise ValueError("request body must be valid JSON") from error
    if not isinstance(body, dict):
        raise ValueError("request body must be an object")
    value = body.get("org_id")
    if not isinstance(value, str) or not value.strip():
        raise ValueError("org_id is required and must be a non-empty string")
    return value.strip()


def _connection():
    """Use a local SQLite file or PostgreSQL credentials supplied by the environment."""
    sqlite_path = os.getenv("SQLITE_DB_PATH")
    if sqlite_path:
        import sqlite3

        return sqlite3.connect(sqlite_path), "?"

    import psycopg2

    return psycopg2.connect(
        host=os.environ["DB_HOST"],
        port=os.getenv("DB_PORT", "5432"),
        database=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        sslmode=os.getenv("DB_SSLMODE", "require"),
    ), "%s"


def get_representatives(org_id: str) -> list[dict[str, Any]]:
    """Fetch distinct users and format nullable address fields."""
    connection, placeholder = _connection()
    try:
        with closing(connection.cursor()) as cursor:
            cursor.execute(QUERY.format(placeholder=placeholder), (org_id,))
            rows = cursor.fetchall()
    finally:
        connection.close()

    representatives = []
    for user_id, full_name, line1, line2, line3, city, zip_code, email, phone in rows:
        address = ", ".join(
            str(part).strip()
            for part in (line1, line2, line3, city, zip_code)
            if part is not None and str(part).strip()
        )
        representatives.append(
            {
                "user_id": user_id,
                "full_name": full_name,
                "address": address,
                "email": email,
                "contact_number": phone,
            }
        )
    return representatives


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    try:
        org_id = _org_id(event)
    except ValueError as error:
        return _response(400, {"error": str(error)})

    try:
        representatives = get_representatives(org_id)
    except Exception:
        logger.exception("Failed to retrieve representatives for org_id=%s", org_id)
        return _response(500, {"error": "Unable to retrieve organization representatives"})

    return _response(
        200,
        {
            "org_id": org_id,
            "total_representatives": len(representatives),
            "representatives": representatives,
        },
    )
