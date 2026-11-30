"""
Issue #717: Request Details > Volunteers > Find Volunteer search API.

The lead volunteer on a request searches for another volunteer to add, by
name, email or phone. One API call per search (the frontend only calls this
when the lead clicks Search or presses Enter); the result table's own
filter/sort/paging works on rows already returned and never calls this API
again.

Table/column names below are taken directly from the issue's own schema
screenshots. Two of them differ from names already in use elsewhere in this
repo, flagged here rather than silently picked, since only whoever wrote
the issue could confirm which is current against the live dev DB:
  - countries / country: the issue says "countries"; volunteer_application_
    analytics.py in this same folder uses the singular "country" for what
    looks like the same table.
  - help_category / help_categories: the issue says singular "help_category";
    volunteer_application_analytics.py and the #573 FK-mapping audit both
    use plural "help_categories" for what looks like the same table.
Both are REAL_TABLE_* constants below so either can be fixed in one place.

user_status_id = 1 meaning "active" (the issue itself marks this
"[confirm]") matches existing code: volunteer_application_analytics.py
already filters on "u.user_status_id = 1" for an active volunteer, so that
reading is used here too.

Caller identity: the issue's request body has no caller field (just
request_id, search_field, query), so the caller's user_id is read from the
API Gateway authorizer context (event.requestContext.authorizer), not from
the request body -- a client-supplied body field could claim to be anyone.
There's no existing precedent for this in the repo (no other Lambda here
checks caller identity), so this is this file's own assumption; worth
confirming against whatever the frontend's real auth setup sends.
"""
import json
import re

import boto3
import psycopg2

REAL_TABLE_REQUESTS = "virginia_dev_saayam_rdbms.requests"
REAL_TABLE_USERS = "virginia_dev_saayam_rdbms.users"
REAL_TABLE_VOLUNTEER_DETAILS = "virginia_dev_saayam_rdbms.volunteer_details"
REAL_TABLE_COUNTRIES = "virginia_dev_saayam_rdbms.countries"
REAL_TABLE_USER_SKILLS = "virginia_dev_saayam_rdbms.user_skills"
REAL_TABLE_HELP_CATEGORY = "virginia_dev_saayam_rdbms.help_category"
REAL_TABLE_VOLUNTEERS_ASSIGNED = "virginia_dev_saayam_rdbms.volunteers_assigned"
REAL_TABLE_VOLUNTEER_RATINGS = "virginia_dev_saayam_rdbms.volunteer_ratings"

ACTIVE_USER_STATUS_ID = 1
GENERAL_CATEGORY_CAT_ID = "0.0.0.0.0"
MIN_NAME_QUERY_LENGTH = 3
MIN_PHONE_DIGITS = 7

# Issue marks this mapping "[confirm]" too; any rating value not in this map
# is ignored rather than guessed at.
RATING_TEXT_TO_STARS = {
    "POOR": 1,
    "BELOW_AVERAGE": 2,
    "AVERAGE": 3,
    "GOOD": 4,
    "EXCELLENT": 5,
}

HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,Authorization",
    "Access-Control-Allow-Methods": "POST,OPTIONS",
}

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _response(status_code, payload):
    return {"statusCode": status_code, "headers": HEADERS, "body": json.dumps(payload)}


def get_db_config(db):
    ssm = boto3.client("ssm", region_name="us-east-1")

    if db == "Virginia":
        parameter_name = "/dev/saayam/db/Virginia/Analytics/user"
    else:
        raise ValueError("Database must be Virginia")

    response = ssm.get_parameter(Name=parameter_name, WithDecryption=True)
    config = response["Parameter"]["Value"]
    config_list = [line.strip() for line in config.splitlines()]

    host = config_list[1].split()[1][1:-2]
    port = int(config_list[5].split()[1][:-1])
    dbname = config_list[4].split()[2][1:-2]
    user = config_list[2].split()[1][1:-2]
    password = config_list[3].split()[1][1:-2]

    return {"host": host, "port": port, "dbname": dbname, "user": user, "password": password}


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


def get_caller_user_id(event):
    authorizer = (event or {}).get("requestContext", {}).get("authorizer", {}) or {}
    claims = authorizer.get("claims", {}) or {}
    return claims.get("sub") or authorizer.get("user_id") or authorizer.get("principalId")


def digits_only(value):
    return re.sub(r"\D", "", value or "")


def validate_request(body, caller_user_id):
    """All structural validation up front, before any DB search. Returns
    (error_status_code, error_message) or (None, None) if the request is
    well-formed. Does NOT check request existence or the lead/403 rule --
    those need a DB lookup and are checked separately in the handler."""
    if body is None:
        return 400, "Request body is required"

    request_id = body.get("request_id")
    if not isinstance(request_id, str) or not request_id.strip():
        return 400, "request_id is required"

    search_field = body.get("search_field")
    if search_field not in ("name", "email", "phone"):
        return 400, "search_field must be one of: name, email, phone"

    query = body.get("query")
    if not isinstance(query, str) or not query.strip():
        return 400, "query is required"
    query = query.strip()

    if search_field == "name" and len(query) < MIN_NAME_QUERY_LENGTH:
        return 400, f"query must be at least {MIN_NAME_QUERY_LENGTH} characters for a name search"
    if search_field == "email" and not EMAIL_RE.match(query):
        return 400, "query must look like an email address for an email search"
    if search_field == "phone" and len(digits_only(query)) < MIN_PHONE_DIGITS:
        return 400, f"query must have at least {MIN_PHONE_DIGITS} digits for a phone search"

    if caller_user_id is None:
        return 401, "Missing or invalid caller"

    return None, None


def load_request(cursor, request_id):
    cursor.execute(
        f"SELECT req_id, lead_volunteer_id, beneficiary_id FROM {REAL_TABLE_REQUESTS} WHERE req_id = %s;",
        (request_id,),
    )
    row = cursor.fetchone()
    if row is None:
        return None
    return {"req_id": row[0], "lead_volunteer_id": row[1], "beneficiary_id": row[2]}


CANDIDATE_BASE_SELECT = f"""
    SELECT
        u.user_id,
        u.full_name,
        u.primary_phone_number,
        u.primary_email_address,
        u.city_name,
        c.country_code,
        (
            SELECT us.cat_id
            FROM {REAL_TABLE_USER_SKILLS} us
            WHERE us.user_id = u.user_id
              AND us.cat_id <> %(general_cat_id)s
            ORDER BY us.last_updated_at DESC, us.cat_id ASC
            LIMIT 1
        ) AS skill_cat_id,
        (
            SELECT ROUND(AVG(
                CASE vr.rating
                    WHEN 'POOR' THEN 1 WHEN 'BELOW_AVERAGE' THEN 2 WHEN 'AVERAGE' THEN 3
                    WHEN 'GOOD' THEN 4 WHEN 'EXCELLENT' THEN 5
                END
            )::numeric, 1)
            FROM {REAL_TABLE_VOLUNTEER_RATINGS} vr
            WHERE vr.user_id = u.user_id
              AND vr.rating IN ('POOR', 'BELOW_AVERAGE', 'AVERAGE', 'GOOD', 'EXCELLENT')
        ) AS rating,
        EXISTS (
            SELECT 1 FROM {REAL_TABLE_VOLUNTEERS_ASSIGNED} va
            WHERE va.req_id = %(req_id)s AND va.volunteer_id = u.user_id
        ) AS already_assigned,
        (lower(u.full_name) = lower(%(exact)s)) AS is_exact
    FROM {REAL_TABLE_VOLUNTEER_DETAILS} vd
    JOIN {REAL_TABLE_USERS} u ON u.user_id = vd.user_id
    LEFT JOIN {REAL_TABLE_COUNTRIES} c ON u.country_id = c.country_id
    WHERE u.user_status_id = %(active_status)s
      AND u.user_id <> %(caller_id)s
      AND (%(beneficiary_id)s IS NULL OR u.user_id <> %(beneficiary_id)s)
"""

CAUSE_LOOKUP = f"SELECT cat_name FROM {REAL_TABLE_HELP_CATEGORY} WHERE cat_id = %s;"


def search_by_name(cursor, query, params):
    sql = CANDIDATE_BASE_SELECT + """
      AND (
        lower(u.full_name) LIKE lower(%(prefix)s) || '%%'
        OR lower(u.first_name) LIKE lower(%(prefix)s) || '%%'
        OR lower(u.last_name) LIKE lower(%(prefix)s) || '%%'
      )
    ORDER BY is_exact DESC, u.full_name ASC;
    """
    params = {**params, "prefix": query, "exact": query}
    cursor.execute(sql, params)
    return cursor.fetchall()


def search_by_email(cursor, query, params):
    sql = CANDIDATE_BASE_SELECT + """
      AND lower(u.primary_email_address) = lower(%(email)s)
    ORDER BY is_exact DESC, u.full_name ASC;
    """
    params = {**params, "email": query, "exact": ""}
    cursor.execute(sql, params)
    return cursor.fetchall()


def search_by_phone(cursor, query, params):
    query_digits = digits_only(query)
    sql = CANDIDATE_BASE_SELECT + """
      AND right(regexp_replace(u.primary_phone_number, '\\D', '', 'g'), length(%(query_digits)s)) = %(query_digits)s
    ORDER BY is_exact DESC, u.full_name ASC;
    """
    params = {**params, "query_digits": query_digits, "exact": ""}
    cursor.execute(sql, params)
    return cursor.fetchall()


def build_location(city_name, country_code):
    if city_name and country_code:
        return f"{city_name}, {country_code}"
    if country_code:
        return country_code
    return None


def row_to_volunteer(cursor, row):
    (user_id, full_name, phone, email, city_name, country_code,
     skill_cat_id, rating, already_assigned, _is_exact) = row

    cause = None
    if skill_cat_id is not None:
        cursor.execute(CAUSE_LOOKUP, (skill_cat_id,))
        cat_row = cursor.fetchone()
        cause = cat_row[0] if cat_row else None

    return {
        "volunteer_id": user_id,
        "name": full_name,
        "cause": cause,
        "location": build_location(city_name, country_code),
        "rating": float(rating) if rating is not None else None,
        "phone": phone,
        "email": email,
        "already_assigned": bool(already_assigned),
    }


SEARCH_FUNCTIONS = {
    "name": search_by_name,
    "email": search_by_email,
    "phone": search_by_phone,
}


def lambda_handler(event, context):
    conn = None
    try:
        body = parse_event_body(event)
        caller_user_id = get_caller_user_id(event)

        error_status, error_message = validate_request(body, caller_user_id)
        if error_status:
            return _response(error_status, {"error": error_message})

        request_id = body["request_id"].strip()
        search_field = body["search_field"]
        query = body["query"].strip()

        db_config = get_db_config("Virginia")
        conn = psycopg2.connect(**db_config)
        cursor = conn.cursor()

        request_row = load_request(cursor, request_id)
        if request_row is None:
            return _response(400, {"error": "request_id does not exist"})

        if request_row["lead_volunteer_id"] is None or request_row["lead_volunteer_id"] != caller_user_id:
            return _response(403, {"error": "Only the lead volunteer for this request can search for volunteers"})

        params = {
            "general_cat_id": GENERAL_CATEGORY_CAT_ID,
            "req_id": request_id,
            "active_status": ACTIVE_USER_STATUS_ID,
            "caller_id": caller_user_id,
            "beneficiary_id": request_row["beneficiary_id"],
        }
        rows = SEARCH_FUNCTIONS[search_field](cursor, query, params)
        volunteers = [row_to_volunteer(cursor, row) for row in rows]

        return _response(200, {
            "request_id": request_id,
            "search_field": search_field,
            "query": query,
            "total": len(volunteers),
            "volunteers": volunteers,
        })

    except Exception as e:
        print("ERROR:", str(type(e).__name__))  # never log the query text, phone/email values or tokens
        return _response(500, {"error": "Internal server error"})

    finally:
        if conn is not None:
            conn.close()
