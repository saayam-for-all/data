"""Find Volunteer search API for Dashboard -> Request Details -> Volunteers (issue #717).

The lead volunteer for a request searches for another volunteer to add to it, by
name, email or phone. The page calls this once per search (Search button or Enter).

Request body (a JSON string from API Gateway, or an object):
    {"request_id": "REQ-000-000-000-0818", "search_field": "name", "query": "jennifer"}

Caller: the signed-in user's user_id, read only from the API Gateway authorizer
claims (see CALLER_ID_CLAIMS), never from the body. Only requests.lead_volunteer_id
for the given request may search.

Response 200:
    {"request_id", "search_field", "query", "total", "volunteers": [
        {"volunteer_id", "name", "cause", "location", "rating", "phone", "email",
         "already_assigned"}, ...]}
Errors: 400 / 401 / 403 with {"error": "..."}, 500 on an unexpected failure.

Data:
    USE_MOCK_DATA=true -> one CSV per table in MOCK_DATA_DIR (local testing only;
                          the CSVs are never committed)
    otherwise          -> Postgres through psycopg2 (DB_HOST, DB_PORT, DB_NAME,
                          DB_USER, DB_PASSWORD, DB_SCHEMA)

Privacy: the search text, phone numbers, email addresses and tokens are never
logged or printed, and dob, gender, addr_ln1-3, zip_code, govt_id_path1/2,
profile_picture_path, time_zone and location coordinates are never read.
"""

import csv
import json
import logging
import os
import re
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal

try:
    import psycopg2
except ImportError:  # keeps the file runnable locally with USE_MOCK_DATA=true
    psycopg2 = None

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,Authorization",
    "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
}

ACTIVE_USER_STATUS_ID = 1  # user_status_id 1 = ACTIVE
PLACEHOLDER_CAT_IDS = frozenset({"0.0.0.0.0"})  # GENERAL_CATEGORY, not a real cause
RATING_STARS = {"POOR": 1, "BELOW_AVERAGE": 2, "AVERAGE": 3, "GOOD": 4, "EXCELLENT": 5}
NAME_MIN_LENGTH = 3
PHONE_MIN_DIGITS = 7
PHONE_MATCH_DIGITS = 10
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Claim that holds the caller's users.user_id, checked in this order. Set
# CALLER_ID_CLAIM to use one specific claim name instead.
CALLER_ID_CLAIMS = ("user_id", "custom:user_id", "userId", "custom:userId")

LEAD_ONLY_ERROR = "Only the lead volunteer for this request can search for volunteers"

# Every table and column this API reads. Nothing else is selected.
TABLES = {
    "volunteer_details": ("user_id",),
    "users": (
        "user_id", "user_status_id", "full_name", "first_name", "last_name",
        "primary_email_address", "primary_phone_number", "city_name", "country_id",
    ),
    "countries": ("country_id", "country_code"),
    "user_skills": ("user_id", "cat_id", "last_updated_at"),
    "help_category": ("cat_id", "cat_name"),
    "requests": ("req_id", "lead_volunteer_id", "beneficiary_id"),
    "volunteers_assigned": ("req_id", "volunteer_id"),
    "volunteer_ratings": ("user_id", "rating"),
}


class ApiError(Exception):
    """An error returned to the caller with its status code."""

    def __init__(self, status_code, message):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #
def clean_text(value):
    """Value as stored, but missing / blank / NaN becomes None (never '' or NaN)."""
    if value is None:
        return None
    if isinstance(value, float) and value != value:  # NaN
        return None
    text = value if isinstance(value, str) else str(value)
    return text if text.strip() else None


def fold(text):
    """Case-insensitive, trimmed, single-spaced form used for name comparisons."""
    return " ".join(text.split()).casefold() if text else ""


def digits_only(text):
    return re.sub(r"\D", "", text or "")


def to_int(value):
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def to_datetime(value):
    """datetime / ISO text -> naive UTC datetime; None if missing or unreadable."""
    if isinstance(value, datetime):
        parsed = value
    else:
        text = clean_text(value)
        if text is None:
            return None
        text = text.strip().replace("Z", "+00:00")
        if re.search(r"[+-]\d{2}$", text):  # Postgres style "+00"
            text += ":00"
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError:
            return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


def cat_id_sort_key(cat_id):
    """Order cat_ids like 3.3.2 < 3.3.10 (numeric parts), not as plain text."""
    return tuple((0, int(part), "") if part.isdigit() else (1, 0, part) for part in cat_id.split("."))


# --------------------------------------------------------------------------- #
# Data loading (the only place that reads tables)
# --------------------------------------------------------------------------- #
class MockDataSource:
    """Reads <table>.csv files from a folder. Local testing only."""

    def __init__(self, data_dir):
        self.data_dir = data_dir
        self._cache = {}

    def close(self):
        pass

    def _rows(self, table):
        if table not in self._cache:
            columns = TABLES[table]
            path = os.path.join(self.data_dir, f"{table}.csv")
            with open(path, newline="", encoding="utf-8") as handle:
                reader = csv.DictReader(handle)
                missing = [col for col in columns if col not in (reader.fieldnames or [])]
                if missing:
                    raise RuntimeError(f"{table}.csv is missing column(s): {', '.join(missing)}")
                # keep only the columns this API is allowed to read
                self._cache[table] = [
                    {col: (row[col] if row[col] not in ("", "NULL") else None) for col in columns}
                    for row in reader
                ]
        return self._cache[table]

    def get_request(self, request_id):
        for row in self._rows("requests"):
            if row["req_id"] == request_id:
                return {"lead_volunteer_id": row["lead_volunteer_id"], "beneficiary_id": row["beneficiary_id"]}
        return None

    def get_active_volunteers(self):
        volunteer_ids = {row["user_id"] for row in self._rows("volunteer_details")}
        country_codes = {row["country_id"]: row["country_code"] for row in self._rows("countries")}
        return [
            {**row, "country_code": country_codes.get(row["country_id"])}
            for row in self._rows("users")
            if row["user_id"] in volunteer_ids and to_int(row["user_status_id"]) == ACTIVE_USER_STATUS_ID
        ]

    def get_skills(self, user_ids):
        names = {row["cat_id"]: row["cat_name"] for row in self._rows("help_category")}
        return [
            {**row, "cat_name": names[row["cat_id"]]}
            for row in self._rows("user_skills")
            if row["user_id"] in user_ids and row["cat_id"] in names
        ]

    def get_ratings(self, user_ids):
        return [row for row in self._rows("volunteer_ratings") if row["user_id"] in user_ids]

    def get_assigned_ids(self, request_id, user_ids):
        return {
            row["volunteer_id"]
            for row in self._rows("volunteers_assigned")
            if row["req_id"] == request_id and row["volunteer_id"] in user_ids
        }


class PostgresDataSource:
    """Reads from Postgres with parameterised queries. One connection per invocation."""

    def __init__(self):
        if psycopg2 is None:
            raise RuntimeError("psycopg2 is not installed; install it or set USE_MOCK_DATA=true")
        schema = os.environ.get("DB_SCHEMA", "virginia_dev_saayam_rdbms")
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", schema):
            raise RuntimeError("Invalid DB_SCHEMA")
        self.schema = schema
        self.conn = psycopg2.connect(
            host=os.environ["DB_HOST"],
            port=os.environ.get("DB_PORT", "5432"),
            dbname=os.environ["DB_NAME"],
            user=os.environ["DB_USER"],
            password=os.environ["DB_PASSWORD"],
            connect_timeout=10,
        )

    def close(self):
        self.conn.close()

    def _query(self, sql, params):
        with self.conn.cursor() as cur:
            cur.execute(sql.format(s=self.schema), params)
            columns = [desc[0] for desc in cur.description]
            return [dict(zip(columns, row)) for row in cur.fetchall()]

    def get_request(self, request_id):
        rows = self._query(
            "SELECT lead_volunteer_id, beneficiary_id FROM {s}.requests WHERE req_id = %s LIMIT 1",
            (request_id,),
        )
        return rows[0] if rows else None

    def get_active_volunteers(self):
        return self._query(
            """
            SELECT u.user_id, u.full_name, u.first_name, u.last_name,
                   u.primary_email_address, u.primary_phone_number,
                   u.city_name, c.country_code
            FROM {s}.volunteer_details vd
            JOIN {s}.users u ON u.user_id = vd.user_id
            LEFT JOIN {s}.countries c ON c.country_id = u.country_id
            WHERE u.user_status_id = %s
            """,
            (ACTIVE_USER_STATUS_ID,),
        )

    def get_skills(self, user_ids):
        return self._query(
            """
            SELECT us.user_id, us.cat_id::text AS cat_id, hc.cat_name, us.last_updated_at
            FROM {s}.user_skills us
            JOIN {s}.help_category hc ON hc.cat_id::text = us.cat_id::text
            WHERE us.user_id = ANY(%s)
            """,
            (list(user_ids),),
        )

    def get_ratings(self, user_ids):
        return self._query(
            "SELECT user_id, rating::text AS rating FROM {s}.volunteer_ratings WHERE user_id = ANY(%s)",
            (list(user_ids),),
        )

    def get_assigned_ids(self, request_id, user_ids):
        rows = self._query(
            "SELECT DISTINCT volunteer_id FROM {s}.volunteers_assigned WHERE req_id = %s AND volunteer_id = ANY(%s)",
            (request_id, list(user_ids)),
        )
        return {row["volunteer_id"] for row in rows}


def open_data_source():
    if os.environ.get("USE_MOCK_DATA", "false").strip().lower() == "true":
        default_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mock_data")
        return MockDataSource(os.environ.get("MOCK_DATA_DIR", default_dir))
    return PostgresDataSource()


# --------------------------------------------------------------------------- #
# Validation and caller check (run once, before any search)
# --------------------------------------------------------------------------- #
def get_caller_id(event):
    """users.user_id of the signed-in caller from the authorizer claims, or 401."""
    context = event.get("requestContext") if isinstance(event, dict) else None
    authorizer = context.get("authorizer") if isinstance(context, dict) else None
    if not isinstance(authorizer, dict):
        raise ApiError(401, "Missing or invalid caller")

    claims = authorizer.get("claims")  # REST API + Cognito authorizer
    if not isinstance(claims, dict):
        jwt = authorizer.get("jwt")  # HTTP API + JWT authorizer
        claims = jwt.get("claims") if isinstance(jwt, dict) else None
    if not isinstance(claims, dict):
        claims = authorizer  # Lambda authorizer context

    configured = os.environ.get("CALLER_ID_CLAIM")
    for claim in (configured,) if configured else CALLER_ID_CLAIMS:
        value = claims.get(claim)
        if isinstance(value, str) and value.strip():
            return value.strip()
    raise ApiError(401, "Missing or invalid caller")


def parse_body(event):
    """The body may be a JSON string (API Gateway) or an object. Empty -> 400."""
    if not isinstance(event, dict):
        raise ApiError(400, "Request body is required")
    if "body" in event:
        body = event["body"]
    else:  # direct invocation with the fields at the top level
        body = {k: v for k, v in event.items() if k not in ("requestContext", "headers")}

    if isinstance(body, str):
        if not body.strip():
            raise ApiError(400, "Request body is required")
        try:
            body = json.loads(body)
        except json.JSONDecodeError:
            raise ApiError(400, "Request body must be valid JSON") from None
    if body is None or body == {}:
        raise ApiError(400, "Request body is required")
    if not isinstance(body, dict):
        raise ApiError(400, "Request body must be a JSON object")
    return body


def validate_name_query(query):
    query = " ".join(query.split())
    if len(query) < NAME_MIN_LENGTH:
        raise ApiError(400, f"Name search needs at least {NAME_MIN_LENGTH} characters")
    return query


def validate_email_query(query):
    query = query.strip()
    if not EMAIL_PATTERN.match(query):
        raise ApiError(400, "query must be a valid email address")
    return query


def validate_phone_query(query):
    query = query.strip()
    if len(digits_only(query)) < PHONE_MIN_DIGITS:
        raise ApiError(400, f"Phone search needs at least {PHONE_MIN_DIGITS} digits")
    return query


def validate_body(body):
    """Returns (request_id, search_field, query) or raises a 400."""
    request_id = body.get("request_id")
    if request_id is None or (isinstance(request_id, str) and not request_id.strip()):
        raise ApiError(400, "request_id is required")
    if not isinstance(request_id, str):
        raise ApiError(400, "request_id must be text")

    search_field = body.get("search_field")
    search_field = search_field.strip().lower() if isinstance(search_field, str) else None
    if search_field not in SEARCH_FIELDS:
        raise ApiError(400, "search_field must be name, email or phone")

    query = body.get("query")
    if query is None or (isinstance(query, str) and not query.strip()):
        raise ApiError(400, "query is required")
    if not isinstance(query, str):
        raise ApiError(400, "query must be text")

    return request_id, search_field, SEARCH_FIELDS[search_field]["validate"](query)


def check_lead(request, caller_id):
    """Only the lead volunteer may search (also 403 when the request has no lead)."""
    lead_id = clean_text(request.get("lead_volunteer_id"))
    if lead_id is None or lead_id.strip() != caller_id:
        raise ApiError(403, LEAD_ONLY_ERROR)


# --------------------------------------------------------------------------- #
# Search steps: one per search_field. Each returns [(volunteer, is_exact), ...]
# --------------------------------------------------------------------------- #
def search_by_name(volunteers, query):
    """Case-insensitive match on the start of full_name, first_name or last_name."""
    target = fold(query)
    matches = []
    for volunteer in volunteers:
        names = [fold(clean_text(volunteer.get(col))) for col in ("full_name", "first_name", "last_name")]
        names = [name for name in names if name]
        if any(name.startswith(target) for name in names):
            matches.append((volunteer, target in names))
    return matches


def search_by_email(volunteers, query):
    """Case-insensitive exact match on primary_email_address."""
    target = query.casefold()
    return [
        (volunteer, True)
        for volunteer in volunteers
        if (clean_text(volunteer.get("primary_email_address")) or "").strip().casefold() == target
    ]


def search_by_phone(volunteers, query):
    """Digits only; the volunteer's digits end with the query digits (full number or last 10)."""
    query_digits = digits_only(query)
    suffix = query_digits[-PHONE_MATCH_DIGITS:]
    matches = []
    for volunteer in volunteers:
        stored = digits_only(clean_text(volunteer.get("primary_phone_number")))
        if stored and stored.endswith(suffix):
            exact = stored == query_digits or (
                len(suffix) == PHONE_MATCH_DIGITS and stored[-PHONE_MATCH_DIGITS:] == suffix
            )
            matches.append((volunteer, exact))
    return matches


# To add a search field, add a validate step and a search step here.
SEARCH_FIELDS = {
    "name": {"validate": validate_name_query, "search": search_by_name},
    "email": {"validate": validate_email_query, "search": search_by_email},
    "phone": {"validate": validate_phone_query, "search": search_by_phone},
}


# --------------------------------------------------------------------------- #
# Response fields
# --------------------------------------------------------------------------- #
def pick_cause(skills):
    """Most recently updated skill (ties: lowest cat_id), skipping the placeholder; None if none."""
    candidates = []
    for skill in skills:
        cat_id = clean_text(skill.get("cat_id"))
        cat_name = clean_text(skill.get("cat_name"))
        if cat_id is None or cat_name is None or cat_id.strip() in PLACEHOLDER_CAT_IDS:
            continue
        candidates.append((to_datetime(skill.get("last_updated_at")), cat_id.strip(), cat_name))
    if not candidates:
        return None

    dated = [c for c in candidates if c[0] is not None]
    if dated:
        latest = max(c[0] for c in dated)
        candidates = [c for c in dated if c[0] == latest]
    return min(candidates, key=lambda c: cat_id_sort_key(c[1]))[2]


def build_location(city, country_code):
    city, country_code = clean_text(city), clean_text(country_code)
    parts = [part.strip() for part in (city, country_code) if part is not None]
    return ", ".join(parts) if parts else None


def average_rating(values):
    """Map text to stars, average, round to 1 decimal; ignore unknown values; None if none."""
    stars = [RATING_STARS[v.strip().upper()] for v in values
             if isinstance(v, str) and v.strip().upper() in RATING_STARS]
    if not stars:
        return None
    average = Decimal(sum(stars)) / Decimal(len(stars))
    return float(average.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def build_results(source, request_id, matches):
    """Turn matches into response rows: exact matches first, then by name."""
    user_ids = {volunteer["user_id"] for volunteer, _ in matches}
    if not user_ids:
        return []

    skills, ratings = {}, {}
    for skill in source.get_skills(user_ids):
        skills.setdefault(skill["user_id"], []).append(skill)
    for rating in source.get_ratings(user_ids):
        ratings.setdefault(rating["user_id"], []).append(rating["rating"])
    assigned = source.get_assigned_ids(request_id, user_ids)

    def sort_key(match):
        volunteer, exact = match
        name = fold(clean_text(volunteer.get("full_name")))
        return (not exact, name == "", name, str(volunteer["user_id"]))

    return [
        {
            "volunteer_id": volunteer["user_id"],
            "name": clean_text(volunteer.get("full_name")),
            "cause": pick_cause(skills.get(volunteer["user_id"], [])),
            "location": build_location(volunteer.get("city_name"), volunteer.get("country_code")),
            "rating": average_rating(ratings.get(volunteer["user_id"], [])),
            "phone": clean_text(volunteer.get("primary_phone_number")),
            "email": clean_text(volunteer.get("primary_email_address")),
            "already_assigned": volunteer["user_id"] in assigned,
        }
        for volunteer, _ in sorted(matches, key=sort_key)
    ]


def build_response(status_code, body):
    """Same response format as the other analytics lambdas."""
    return {"statusCode": status_code, "headers": HEADERS, "body": json.dumps(body)}


# --------------------------------------------------------------------------- #
# Handler
# --------------------------------------------------------------------------- #
def lambda_handler(event, context):
    source = None
    try:
        # 1. Validation and the caller check, once, before any search
        caller_id = get_caller_id(event)
        request_id, search_field, query = validate_body(parse_body(event))

        source = open_data_source()
        request = source.get_request(request_id)
        if request is None:
            raise ApiError(400, "Request not found")
        check_lead(request, caller_id)

        # 2. Who can appear: active volunteers, never the caller or the beneficiary
        excluded = {caller_id, (clean_text(request.get("beneficiary_id")) or "").strip()}
        volunteers = [v for v in source.get_active_volunteers() if str(v["user_id"]).strip() not in excluded]

        # 3. Search on the chosen field, then build the response rows
        matches = SEARCH_FIELDS[search_field]["search"](volunteers, query)
        results = build_results(source, request_id, matches)

        return build_response(200, {
            "request_id": request_id,
            "search_field": search_field,
            "query": query,
            "total": len(results),
            "volunteers": results,
        })

    except ApiError as exc:
        return build_response(exc.status_code, {"error": exc.message})
    except Exception as exc:  # log the error type only: no query text, contact details or tokens
        logger.error("Volunteer search failed: %s", type(exc).__name__)
        return build_response(500, {"error": "Internal server error"})
    finally:
        if source is not None:
            try:
                source.close()
            except Exception:
                pass


if __name__ == "__main__":
    # Local test: USE_MOCK_DATA=true MOCK_DATA_DIR=<folder with the table CSVs> python volunteer_search_api.py
    # Contact details and search text are masked in this printout.
    os.environ.setdefault("USE_MOCK_DATA", "true")

    request_id = os.environ.get("DEMO_REQUEST_ID", "REQ-000-000-000-0818")
    lead_id = os.environ.get("DEMO_LEAD_ID", "SID-00-000-000-000-000-100")
    other_id = os.environ.get("DEMO_OTHER_USER_ID", "SID-00-000-000-000-000-309")

    def event_for(body, caller=lead_id):
        event = {"body": json.dumps(body) if isinstance(body, dict) else body}
        if caller:
            event["requestContext"] = {"authorizer": {"claims": {"user_id": caller}}}
        return event

    def mask(row):
        phone, email = row.get("phone"), row.get("email")
        row["phone"] = f"***{digits_only(phone)[-4:]}" if phone else None
        row["email"] = f"{email[0]}***@{email.split('@')[-1]}" if email and "@" in email else (email and "***")
        return row

    def show(title, event):
        result = lambda_handler(event, None)
        body = json.loads(result["body"])
        if "query" in body:
            body["query"] = "<hidden>"
        for row in body.get("volunteers", []):
            mask(row)
        print(f"=== {title} ===")
        print(f"statusCode: {result['statusCode']}")
        print(json.dumps(body, indent=2))
        print()

    show("Search by name", event_for({"request_id": request_id, "search_field": "name", "query": "jennifer"}))
    show("Search by email (mixed case)", event_for(
        {"request_id": request_id, "search_field": "email", "query": "Jennifer.Lee309@Example.com"}))
    show("Search by phone (formatted, last 10 digits)", event_for(
        {"request_id": request_id, "search_field": "phone", "query": "(763) 502-6781"}))
    show("No matches", event_for({"request_id": request_id, "search_field": "name", "query": "zzzz"}))
    show("400 - name query shorter than 3 characters", event_for(
        {"request_id": request_id, "search_field": "name", "query": "je"}))
    show("401 - no caller", event_for({"request_id": request_id, "search_field": "name", "query": "jennifer"}, None))
    show("403 - caller is not the lead", event_for(
        {"request_id": request_id, "search_field": "name", "query": "jennifer"}, other_id))
