"""Search active volunteers on behalf of a request's lead volunteer."""

import json
import re
from contextlib import closing

SCHEMA_NAME = "virginia_dev_saayam_rdbms"
DB_PARAMETER = "/dev/saayam/db/Virginia/Analytics/user"
LEAD_REQUIRED = "Only the lead volunteer for this request can search for volunteers"

NAME_COLUMNS = (
    "lower(btrim(u.full_name))",
    "lower(btrim(u.first_name))",
    "lower(btrim(u.last_name))",
)
EMAIL_COLUMN = "lower(u.primary_email_address)"
PHONE_DIGITS = "regexp_replace(u.primary_phone_number, '[^0-9]', '', 'g')"


class InvalidSearch(ValueError):
    """Represent an invalid request body or search query."""


def search_by_name(query):
    """Validate a name and build literal prefix and exact-match predicates."""
    if len(query) < 3:
        raise InvalidSearch("Name query must contain at least 3 characters")
    prefix = " OR ".join(f"strpos({column}, lower(%(query)s)) = 1" for column in NAME_COLUMNS)
    exact = " OR ".join(f"{column} = lower(%(query)s)" for column in NAME_COLUMNS)
    return prefix, exact, query


def search_by_email(query):
    """Validate an email and match the entire stored address."""
    if not re.fullmatch(r"[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+", query):
        raise InvalidSearch("Query must be a valid email address")
    exact = f"{EMAIL_COLUMN} = lower(%(query)s)"
    return exact, exact, query


def search_by_phone(query):
    """Match a normalized phone suffix, prioritizing full-number matches."""
    digits = re.sub(r"[^0-9]", "", query)
    if len(digits) < 7:
        raise InvalidSearch("Phone query must contain at least 7 digits")
    suffix = f"right({PHONE_DIGITS}, length(%(query)s)) = %(query)s"
    exact = f"{PHONE_DIGITS} = %(query)s"
    return suffix, exact, digits


SEARCH_FIELDS = {
    "name": search_by_name,
    "email": search_by_email,
    "phone": search_by_phone,
}


def build_response(status_code, body):
    """Return the standard API Gateway JSON response."""
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Cache-Control": "no-store",
        },
        "body": json.dumps(body, allow_nan=False),
    }


def parse_search(body):
    """Validate either form of the request body and prepare the search."""
    if isinstance(body, str):
        if not body.strip():
            raise InvalidSearch("Request body is required")
        try:
            body = json.loads(body)
        except (ValueError, RecursionError):
            raise InvalidSearch("Request body must be valid JSON") from None
    if body is None or body == {}:
        raise InvalidSearch("Request body is required")
    if not isinstance(body, dict):
        raise InvalidSearch("Request body must be a JSON object")

    request_id = body.get("request_id")
    if not isinstance(request_id, str) or not request_id.strip() or "\x00" in request_id:
        raise InvalidSearch("request_id is required")
    field = body.get("search_field")
    if not isinstance(field, str) or field not in SEARCH_FIELDS:
        raise InvalidSearch("search_field must be name, email or phone")
    query = body.get("query")
    if not isinstance(query, str) or not query.strip() or "\x00" in query:
        raise InvalidSearch("query is required")

    query = query.strip()
    return request_id.strip(), field, query, SEARCH_FIELDS[field](query)


def get_caller_id(event):
    """Read the application user ID only from API Gateway's authorizer."""
    try:
        authorizer = event.get("requestContext", {}).get("authorizer") or {}
        jwt = authorizer.get("jwt") or {}
        claims = jwt.get("claims") or authorizer.get("claims") or {}
        context = authorizer.get("lambda") or authorizer
        caller_id = (
            claims.get("user_id")
            or claims.get("custom:user_id")
            or context.get("user_id")
        )
    except AttributeError:
        return None
    if isinstance(caller_id, str) and "\x00" not in caller_id:
        return caller_id.strip() or None
    return None


def get_db_connection():
    """Connect using the shared analytics DB credentials."""
    import boto3
    import psycopg2
    from psycopg2.extras import RealDictCursor

    ssm = boto3.client("ssm", region_name="us-east-1")
    parameter = ssm.get_parameter(Name=DB_PARAMETER, WithDecryption=True)
    creds = json.loads(parameter["Parameter"]["Value"])
    return psycopg2.connect(
        host=creds["HOST"],
        database=creds["DATABASE NAME"],
        user=creds["USERNAME"],
        password=creds["PASSWORD"],
        port=creds["PORT"],
        sslmode="require",
        cursor_factory=RealDictCursor,
    )


def load_volunteers(cursor, request_id, caller_id, search):
    """Authorize the caller, then fetch matching rows in the same snapshot."""
    cursor.execute(
        f"""
        SELECT lead_volunteer_id, beneficiary_id
        FROM {SCHEMA_NAME}.requests
        WHERE req_id = %s
        """,
        (request_id,),
    )
    request = cursor.fetchone()
    if request is None:
        return 400, {"error": "Request does not exist"}
    if request["lead_volunteer_id"] != caller_id:
        return 403, {"error": LEAD_REQUIRED}

    predicate, exact, query = search
    # Both SQL fragments come from SEARCH_FIELDS. All inputs are bound below.
    cursor.execute(
        f"""
        SELECT u.user_id AS volunteer_id,
               CASE WHEN btrim(u.full_name) <> '' THEN u.full_name END AS name,
               skill.cause,
               nullif(concat_ws(', ', nullif(btrim(u.city_name), ''),
                                nullif(btrim(c.country_code), '')), '') AS location,
               ratings.rating,
               CASE WHEN btrim(u.primary_phone_number) <> ''
                    THEN u.primary_phone_number END AS phone,
               CASE WHEN btrim(u.primary_email_address) <> ''
                    THEN u.primary_email_address END AS email,
               EXISTS (
                   SELECT 1 FROM {SCHEMA_NAME}.volunteers_assigned va
                   WHERE va.req_id = %(request_id)s AND va.volunteer_id = u.user_id
               ) AS already_assigned
        FROM {SCHEMA_NAME}.users u
        LEFT JOIN {SCHEMA_NAME}.countries c ON c.country_id = u.country_id
        LEFT JOIN LATERAL (
            SELECT hc.cat_name AS cause
            FROM {SCHEMA_NAME}.user_skills us
            JOIN {SCHEMA_NAME}.help_category hc ON hc.cat_id = us.cat_id
            WHERE us.user_id = u.user_id AND us.cat_id::text <> '0.0.0.0.0'
              AND nullif(btrim(hc.cat_name), '') IS NOT NULL
            ORDER BY us.last_updated_at DESC NULLS LAST, us.cat_id::text
            LIMIT 1
        ) skill ON true
        LEFT JOIN LATERAL (
            SELECT round(avg(CASE vr.rating
                WHEN 'POOR' THEN 1
                WHEN 'BELOW_AVERAGE' THEN 2
                WHEN 'AVERAGE' THEN 3
                WHEN 'GOOD' THEN 4
                WHEN 'EXCELLENT' THEN 5
            END), 1)::float8 AS rating
            FROM {SCHEMA_NAME}.volunteer_ratings vr
            WHERE vr.user_id = u.user_id
        ) ratings ON true
        WHERE u.user_status_id = 1
          AND u.user_id <> %(caller_id)s
          AND u.user_id IS DISTINCT FROM %(beneficiary_id)s
          AND EXISTS (
              SELECT 1 FROM {SCHEMA_NAME}.volunteer_details vd WHERE vd.user_id = u.user_id
          )
          AND ({predicate})
        ORDER BY coalesce(({exact}), false) DESC,
                 lower(nullif(btrim(u.full_name), '')) NULLS LAST,
                 u.user_id
        """,
        {
            "request_id": request_id,
            "caller_id": caller_id,
            "beneficiary_id": request["beneficiary_id"],
            "query": query,
        },
    )
    return 200, cursor.fetchall()


def lambda_handler(event, context):
    """Validate, authorize and return the volunteer matches."""
    try:
        request_id, field, query, search = parse_search(event.get("body"))
    except InvalidSearch as error:
        return build_response(400, {"error": str(error)})

    caller_id = get_caller_id(event)
    if caller_id is None:
        return build_response(401, {"error": "Missing or invalid caller"})

    try:
        with closing(get_db_connection()) as connection:
            connection.set_session(isolation_level="REPEATABLE READ", readonly=True)
            with connection.cursor() as cursor:
                status, result = load_volunteers(cursor, request_id, caller_id, search)
    except Exception:
        # Database exceptions can contain search parameters or connection details.
        return build_response(500, {"error": "Unable to search for volunteers"})

    if status != 200:
        return build_response(status, result)
    return build_response(200, {
        "request_id": request_id,
        "search_field": field,
        "query": query,
        "total": len(result),
        "volunteers": result,
    })
