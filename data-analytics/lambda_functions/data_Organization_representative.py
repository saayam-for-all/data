"""Return the users mapped to one organization for the analytics dashboard."""

import json
import logging
import os
from contextlib import closing

import boto3
import psycopg2
from psycopg2.extras import RealDictCursor

logger = logging.getLogger(__name__)

# EXISTS returns each user once even if several mappings match.
REPRESENTATIVES_SQL = """
    SELECT u.user_id, u.full_name,
           CONCAT_WS(', ',
               NULLIF(TRIM(u.addr_ln1), ''),
               NULLIF(TRIM(u.addr_ln2), ''),
               NULLIF(TRIM(u.addr_ln3), ''),
               NULLIF(TRIM(u.city_name), ''),
               NULLIF(TRIM(u.zip_code), '')
           ) AS address,
           u.primary_email_address AS email,
           u.primary_phone_number AS contact_number
    FROM virginia_dev_saayam_rdbms.users AS u
    WHERE EXISTS (
        SELECT 1 FROM virginia_dev_saayam_rdbms.user_org_map AS m
        WHERE m.org_id = %s AND m.user_id = u.user_id
    )
    ORDER BY u.full_name, u.user_id
"""


def get_db_connection():
    local_dsn = os.getenv("ORG_REPRESENTATIVES_LOCAL_DSN")
    if local_dsn:
        return psycopg2.connect(local_dsn, connect_timeout=5)

    ssm = boto3.client("ssm", region_name="us-east-1")
    parameter = ssm.get_parameter(
        Name="/dev/saayam/db/Virginia/Analytics/user", WithDecryption=True
    )
    creds = json.loads(parameter["Parameter"]["Value"])
    return psycopg2.connect(
        host=creds["HOST"],
        database=creds["DATABASE NAME"],
        user=creds["USERNAME"],
        password=creds["PASSWORD"],
        port=creds["PORT"],
        sslmode="require",
        connect_timeout=5,
    )


def build_response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json", "Cache-Control": "no-store"},
        "body": body,
    }


def fetch_organization_representatives(connection, org_id):
    with connection.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(REPRESENTATIVES_SQL, (org_id,))
        return cursor.fetchall()


def lambda_handler(event, context):
    org_id = event.get("org_id") if isinstance(event, dict) else None
    if org_id is None:
        return build_response(400, {"error": "org_id is required"})
    if not isinstance(org_id, str):
        return build_response(400, {"error": "org_id must be a string"})

    org_id = org_id.strip()
    if not org_id or "\x00" in org_id or len(org_id) > 255:
        return build_response(400, {"error": "org_id must contain 1 to 255 valid characters"})

    try:
        with closing(get_db_connection()) as connection:
            representatives = fetch_organization_representatives(connection, org_id)
    except Exception as exc:
        # Database errors may include connection details or personal data.
        logger.error("Organization representative lookup failed (%s)", type(exc).__name__)
        return build_response(500, {"error": "Unable to retrieve organization representatives"})

    return build_response(200, {
        "org_id": org_id,
        "total_representatives": len(representatives),
        "representatives": representatives,
    })
