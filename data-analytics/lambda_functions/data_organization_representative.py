"""
Issue #773: data_Organization_representative API.

Given an org_id, returns the users associated with that organization via
user_org_map, with their contact details from users. Lambda deployment is
out of scope for this issue ("AWS Lambda deployment will be handled
separately") -- this is meant to be exercised locally against a real or
mock Postgres instance first.

Acceptance criteria and where each is met:
  1. org_id is mandatory             -> validate_org_id()
  2. every representative returned   -> plain JOIN on user_org_map, no LIMIT
  3. only the required fields        -> QUERY selects exactly user_id,
                                         full_name, address, email,
                                         contact_number; the issue's own
                                         reference SQL also selects
                                         user_role, which isn't in the
                                         issue's expected response or
                                         acceptance criteria, so it's left
                                         out here
  4. no duplicate representatives    -> SELECT DISTINCT on exactly the
                                         returned columns; a user mapped to
                                         the same org under two different
                                         roles collapses to one row since
                                         user_role is never selected
  5. NULL/missing address handled    -> CONCAT_WS skips NULL parts on its
                                         own; NULLIF(..., '') added so an
                                         empty-string part is treated the
                                         same as NULL (the issue's own
                                         reference SQL doesn't do this);
                                         an address with every part blank
                                         comes back as null, not ""
  6. empty list when none associated -> a query with zero matching rows is
                                         already a success response with an
                                         empty list, not an error
  7. missing/invalid input errors    -> validate_org_id()
  8. exception handling and logging  -> try/except around the DB work,
                                         logger.exception() never logs the
                                         org_id value itself or credentials
  9. unit tests + sample payloads    -> test_data_organization_representative.py,
                                         sample payloads in SAMPLE_PAYLOADS
 10. existing API coding standards   -> _response()/parse_event_body()/
                                         get_db_config() match the shape
                                         already used by this folder's
                                         other Lambdas (e.g.
                                         volunteer_search_api.py)
"""
import json
import logging

import boto3
import psycopg2

logger = logging.getLogger()
logger.setLevel(logging.INFO)

REAL_TABLE_USER_ORG_MAP = "virginia_dev_saayam_rdbms.user_org_map"
REAL_TABLE_USERS = "virginia_dev_saayam_rdbms.users"

HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,Authorization",
    "Access-Control-Allow-Methods": "POST,OPTIONS",
}

QUERY = f"""
    SELECT DISTINCT
        u.user_id,
        u.full_name,
        NULLIF(CONCAT_WS(', ',
            NULLIF(u.addr_ln1, ''), NULLIF(u.addr_ln2, ''), NULLIF(u.addr_ln3, ''),
            NULLIF(u.city_name, ''), NULLIF(u.zip_code, '')
        ), '') AS address,
        u.primary_email_address AS email,
        u.primary_phone_number AS contact_number
    FROM {REAL_TABLE_USER_ORG_MAP} uom
    JOIN {REAL_TABLE_USERS} u ON uom.user_id = u.user_id
    WHERE uom.org_id = %s
    ORDER BY u.full_name;
"""

SAMPLE_PAYLOADS = {
    "valid": {"org_id": "ORG-001"},
    "missing_org_id": {},
    "blank_org_id": {"org_id": "   "},
    "wrong_type_org_id": {"org_id": 123},
    "unknown_org_id": {"org_id": "ORG-DOES-NOT-EXIST"},
}


def _response(status_code, payload):
    return {"statusCode": status_code, "headers": HEADERS, "body": json.dumps(payload)}


def get_db_config():
    ssm = boto3.client("ssm", region_name="us-east-1")
    parameter_name = "/dev/saayam/db/Virginia/Analytics/user"
    response = ssm.get_parameter(Name=parameter_name, WithDecryption=True)
    config = response["Parameter"]["Value"]
    config_list = [line.strip() for line in config.splitlines()]

    return {
        "host": config_list[1].split()[1][1:-2],
        "port": int(config_list[5].split()[1][:-1]),
        "dbname": config_list[4].split()[2][1:-2],
        "user": config_list[2].split()[1][1:-2],
        "password": config_list[3].split()[1][1:-2],
    }


def parse_event_body(event):
    if not event:
        return None
    body = event.get("body")
    if body is None:
        return None
    if isinstance(body, dict):
        return body
    if isinstance(body, str):
        try:
            return json.loads(body)
        except json.JSONDecodeError:
            return None
    return None


def validate_org_id(body):
    if body is None:
        return None, "Request body is required"
    org_id = body.get("org_id")
    if not isinstance(org_id, str) or not org_id.strip():
        return None, "org_id is required"
    return org_id.strip(), None


def row_to_representative(row):
    user_id, full_name, address, email, contact_number = row
    return {
        "user_id": user_id,
        "full_name": full_name,
        "address": address,
        "email": email,
        "contact_number": contact_number,
    }


def lambda_handler(event, context):
    conn = None
    try:
        body = parse_event_body(event)
        org_id, error_message = validate_org_id(body)
        if error_message:
            return _response(400, {"error": error_message})

        conn = psycopg2.connect(**get_db_config())
        cursor = conn.cursor()
        cursor.execute(QUERY, (org_id,))
        rows = cursor.fetchall()

        representatives = [row_to_representative(row) for row in rows]
        return _response(200, {
            "org_id": org_id,
            "total_representatives": len(representatives),
            "representatives": representatives,
        })

    except Exception:
        logger.exception("data_organization_representative error")  # never logs org_id or DB credentials
        return _response(500, {"error": "Internal server error"})

    finally:
        if conn is not None:
            conn.close()
