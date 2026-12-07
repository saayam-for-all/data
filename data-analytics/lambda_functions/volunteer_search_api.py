"""Find Volunteer search API for Request Details -> Volunteers (issue #717).

The lead volunteer of a help request searches for another volunteer to add to
that request, by name, email or phone. The frontend calls this once per Search
click (not per keystroke) and pages the results in the browser.

Request body (a JSON string from API Gateway, or an object):
    {"request_id": "REQ-...", "search_field": "name" | "email" | "phone", "query": "..."}

Caller: the signed-in user's id comes from the API Gateway authorizer
(requestContext.authorizer), never from the body. Only the request's lead
volunteer (requests.lead_volunteer_id) may search.

Response: the same envelope as the other analytics APIs (statusCode, CORS
headers and a JSON string body):
    200 {"request_id", "search_field", "query", "total", "volunteers": [
            {"volunteer_id", "name", "cause", "location", "rating",
             "phone", "email", "already_assigned"}]}
    400 / 401 / 403 / 500 {"error": "..."}

Configuration (environment variables):
    USE_MOCK_DATA     "true" reads one CSV per table from MOCK_DATA_DIR (local
                      testing only; default folder: mock_data next to this file)
    DB_SCHEMA         schema holding the tables (default virginia_dev_saayam_rdbms)
    DB_SSM_PARAMETER  SSM parameter with the database credentials
                      (default /dev/saayam/db/Virginia/Analytics/user)
    SSM_REGION        region of that parameter (default us-east-1)
    DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD
                      used instead of SSM when DB_HOST is set (local PostgreSQL)
    CALLER_ID_CLAIMS  authorizer claims that hold the caller's user_id, in
                      order (default "user_id,custom:user_id"; there is no
                      fallback to sub)

Privacy: only the columns named in the data-loading section are read, and the
search text, contact details, user ids and tokens are never logged or printed.
"""

import base64
import csv
import json
import logging
import os
import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# --------------------------------------------------------------------------- #
# Rules and messages
# --------------------------------------------------------------------------- #
ACTIVE_STATUS_ID = 1                    # users.user_status_id meaning "active"
PLACEHOLDER_CAT_ID = "0.0.0.0.0"        # GENERAL_CATEGORY is not a real cause
PLACEHOLDER_CAT_NAME = "GENERAL_CATEGORY"
RATING_STARS = {"POOR": 1, "BELOW_AVERAGE": 2, "AVERAGE": 3, "GOOD": 4, "EXCELLENT": 5}
MIN_NAME_CHARS = 3
MIN_PHONE_DIGITS = 10
PHONE_MATCH_DIGITS = 10                 # numbers are compared on their last 10 digits

EXACT, PARTIAL = 0, 1                   # match quality; exact matches sort first

DEFAULT_SCHEMA = "virginia_dev_saayam_rdbms"
DEFAULT_SSM_PARAMETER = "/dev/saayam/db/Virginia/Analytics/user"
DEFAULT_SSM_REGION = "us-east-1"
DEFAULT_CALLER_ID_CLAIMS = "user_id,custom:user_id"
DEFAULT_MOCK_DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mock_data")

HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,Authorization",
    "Access-Control-Allow-Methods": "POST,OPTIONS",
}

MESSAGES = {
    "empty_body": "Request body is required",
    "invalid_json": "Request body must be valid JSON",
    "not_object": "Request body must be a JSON object",
    "request_id_required": "request_id is required",
    "request_id_text": "request_id must be text",
    "request_not_found": "Request not found",
    "search_field_invalid": "search_field must be one of: name, email, phone",
    "query_required": "query is required",
    "query_text": "query must be text",
    "name_too_short": f"Name query must be at least {MIN_NAME_CHARS} characters",
    "email_invalid": "An email search needs a valid email address",
    "phone_too_short": f"Phone query must contain at least {MIN_PHONE_DIGITS} digits",
    "caller": "Authentication required",
    "not_lead": "Only the lead volunteer for this request can search for volunteers",
    "internal": "Internal server error",
}


class ApiError(Exception):
    """A client error, returned as {"error": message} with its status code."""

    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


class DataSourceError(RuntimeError):
    """A configuration or data-file problem on our side (500). Its message is safe to log."""


def build_response(status_code: int, body: dict) -> dict:
    """Wrap a body in the analytics API envelope; NaN can never reach the JSON."""
    return {
        "statusCode": status_code,
        "headers": dict(HEADERS),
        "body": json.dumps(body, allow_nan=False),
    }


# --------------------------------------------------------------------------- #
# Small value helpers
# --------------------------------------------------------------------------- #
def _clean_text(value) -> Optional[str]:
    """Stored text unchanged, or None when the value is missing (None, NaN or blank)."""
    if value is None or (isinstance(value, float) and value != value):
        return None
    text = value if isinstance(value, str) else str(value)
    return text if text.strip() else None


def _clean_id(value) -> Optional[str]:
    """An id as trimmed text, or None when missing."""
    text = _clean_text(value)
    return text.strip() if text is not None else None


def _is_active(status) -> bool:
    """True when user_status_id means active (accepts 1, "1" or "1.0")."""
    if isinstance(status, bool):
        return False
    try:
        return Decimal(str(status).strip()) == ACTIVE_STATUS_ID
    except InvalidOperation:
        return False


def _normalize_name(value: str) -> str:
    """Trim, collapse inner spaces and ignore case."""
    return " ".join(value.split()).casefold()


def _digits(value: str) -> str:
    """Keep only the digits 0-9 (drops spaces, dashes, brackets and a leading +)."""
    return re.sub(r"[^0-9]", "", value)


# --------------------------------------------------------------------------- #
# Search steps: one per search_field
# --------------------------------------------------------------------------- #
# Each step has prepare(query) -> term, which raises a 400 for a bad query, and
# match(volunteer, term) -> EXACT, PARTIAL or None. To add a search field, write
# these two functions and register them in SEARCH_FIELDS.
def prepare_name_query(query: str) -> str:
    """Name: trimmed, case-insensitive, at least 3 characters."""
    trimmed = " ".join(query.split())
    if len(trimmed) < MIN_NAME_CHARS:
        raise ApiError(400, MESSAGES["name_too_short"])
    return trimmed.casefold()


def match_name(volunteer: dict, term: str) -> Optional[int]:
    """Match the start of full_name, first_name or last_name.

    Exact only when the whole full_name equals the query. A first-name or
    last-name match on its own, or a full_name that only starts with the
    query, is a partial match.
    """
    full_name = _clean_text(volunteer.get("full_name"))
    if full_name is not None and _normalize_name(full_name) == term:
        return EXACT
    names = [
        _normalize_name(text)
        for text in (_clean_text(volunteer.get(key)) for key in ("full_name", "first_name", "last_name"))
        if text is not None
    ]
    if any(name.startswith(term) for name in names):
        return PARTIAL
    return None


_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def prepare_email_query(query: str) -> str:
    """Email: must look like an email address; compared without case."""
    trimmed = query.strip()
    if not _EMAIL_PATTERN.match(trimmed):
        raise ApiError(400, MESSAGES["email_invalid"])
    return trimmed.casefold()


def match_email(volunteer: dict, term: str) -> Optional[int]:
    """Case-insensitive exact match on primary_email_address."""
    stored = _clean_text(volunteer.get("primary_email_address"))
    if stored is not None and stored.strip().casefold() == term:
        return EXACT
    return None


def prepare_phone_query(query: str) -> str:
    """Phone: digits only, at least 10 of them; returns the last 10 digits."""
    digits = _digits(query)
    if len(digits) < MIN_PHONE_DIGITS:
        raise ApiError(400, MESSAGES["phone_too_short"])
    return digits[-PHONE_MATCH_DIGITS:]


def match_phone(volunteer: dict, term: str) -> Optional[int]:
    """Match when the last 10 digits of the stored number equal the query's last 10.

    Formatting and any country code are ignored, so "(763) 502-6781" and
    "+1 763 502 6781" find the same volunteer. A stored number with fewer
    than 10 digits never matches.
    """
    stored = _clean_text(volunteer.get("primary_phone_number"))
    digits = _digits(stored) if stored is not None else ""
    if len(digits) >= PHONE_MATCH_DIGITS and digits[-PHONE_MATCH_DIGITS:] == term:
        return EXACT
    return None


@dataclass(frozen=True)
class SearchField:
    """How one search_field validates its query and matches a volunteer."""

    prepare: Callable[[str], str]
    match: Callable[[dict, str], Optional[int]]


SEARCH_FIELDS: Dict[str, SearchField] = {
    "name": SearchField(prepare_name_query, match_name),
    "email": SearchField(prepare_email_query, match_email),
    "phone": SearchField(prepare_phone_query, match_phone),
}


# --------------------------------------------------------------------------- #
# Validation and the caller check (run once, before any search)
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class SearchRequest:
    """A validated search: the echoed inputs plus the normalized search term."""

    request_id: str
    search_field: str
    query: str
    term: str


# API Gateway envelope keys; without a "body" key, the rest of the event is the body.
_ENVELOPE_KEYS = frozenset({
    "requestContext", "headers", "multiValueHeaders", "httpMethod", "isBase64Encoded",
    "path", "resource", "pathParameters", "queryStringParameters",
    "multiValueQueryStringParameters", "stageVariables", "version", "routeKey",
    "rawPath", "rawQueryString", "cookies",
})


def _caller_claim_names() -> List[str]:
    """Claim names that may hold the caller's user_id, in priority order."""
    configured = os.environ.get("CALLER_ID_CLAIMS") or DEFAULT_CALLER_ID_CLAIMS
    return [name.strip() for name in configured.split(",") if name.strip()]


def get_caller_id(event) -> str:
    """The caller's user_id from the API Gateway authorizer; 401 when missing or invalid.

    Looks in the Cognito authorizer claims (REST API), the JWT authorizer claims
    (HTTP API) and a Lambda authorizer context. Only the user_id claims in
    CALLER_ID_CLAIMS count; a token without one gets a 401 even if it has a sub.
    The body is never trusted for identity.
    """
    context = event.get("requestContext") if isinstance(event, dict) else None
    authorizer = context.get("authorizer") if isinstance(context, dict) else None
    if not isinstance(authorizer, dict):
        raise ApiError(401, MESSAGES["caller"])
    jwt = authorizer.get("jwt")
    sources = [
        authorizer.get("claims"),
        jwt.get("claims") if isinstance(jwt, dict) else None,
        authorizer.get("lambda"),
        authorizer,
    ]
    for source in sources:
        if not isinstance(source, dict):
            continue
        for claim in _caller_claim_names():
            if source.get(claim) is None:
                continue
            value = source[claim]
            if isinstance(value, str) and value.strip():
                return value.strip()
            raise ApiError(401, MESSAGES["caller"])
    raise ApiError(401, MESSAGES["caller"])


def parse_body(event) -> dict:
    """The request body as a dict, from a JSON string (API Gateway) or an object."""
    if not isinstance(event, dict):
        raise ApiError(400, MESSAGES["not_object"])
    if "body" in event:
        body = event["body"]
    else:  # direct invocation or test event: the fields sit on the event itself
        body = {key: value for key, value in event.items() if key not in _ENVELOPE_KEYS}
    if isinstance(body, str):
        if event.get("isBase64Encoded"):
            try:
                body = base64.b64decode(body, validate=True).decode("utf-8")
            except (ValueError, UnicodeDecodeError):
                raise ApiError(400, MESSAGES["invalid_json"]) from None
        if not body.strip():
            raise ApiError(400, MESSAGES["empty_body"])
        try:
            body = json.loads(body)
        except ValueError:
            raise ApiError(400, MESSAGES["invalid_json"]) from None
    if body is None or body == {}:
        raise ApiError(400, MESSAGES["empty_body"])
    if not isinstance(body, dict):
        raise ApiError(400, MESSAGES["not_object"])
    return body


def validate_search_request(body: dict) -> SearchRequest:
    """Check request_id, search_field and query (400 with the matching message)."""
    request_id = body.get("request_id")
    if request_id is None or (isinstance(request_id, str) and not request_id.strip()):
        raise ApiError(400, MESSAGES["request_id_required"])
    if not isinstance(request_id, str):
        raise ApiError(400, MESSAGES["request_id_text"])

    search_field = body.get("search_field")
    search_field = search_field.strip().lower() if isinstance(search_field, str) else None
    if search_field not in SEARCH_FIELDS:
        raise ApiError(400, MESSAGES["search_field_invalid"])

    query = body.get("query")
    if query is None or (isinstance(query, str) and not query.strip()):
        raise ApiError(400, MESSAGES["query_required"])
    if not isinstance(query, str):
        raise ApiError(400, MESSAGES["query_text"])

    term = SEARCH_FIELDS[search_field].prepare(query)
    return SearchRequest(request_id.strip(), search_field, query, term)


def authorize_lead(request: Optional[dict], caller_id: str) -> None:
    """400 if the request does not exist; 403 unless the caller is its lead volunteer."""
    if request is None:
        raise ApiError(400, MESSAGES["request_not_found"])
    lead_id = _clean_id(request.get("lead_volunteer_id"))
    if lead_id is None or lead_id != caller_id:
        raise ApiError(403, MESSAGES["not_lead"])


# --------------------------------------------------------------------------- #
# Response field mapping
# --------------------------------------------------------------------------- #
def _to_datetime(value) -> Optional[datetime]:
    """A timestamp (datetime, date or ISO text) as naive UTC, or None when missing or unreadable."""
    if isinstance(value, datetime):
        moment = value
    elif isinstance(value, date):
        moment = datetime(value.year, value.month, value.day)
    else:
        text = _clean_text(value)
        if text is None:
            return None
        try:
            moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    if moment.tzinfo is not None:
        moment = moment.astimezone(timezone.utc).replace(tzinfo=None)
    return moment


def _cat_id_order(cat_id: str) -> Tuple:
    """Order dotted category ids part by part as numbers (3.3.2 before 3.3.10)."""
    return tuple((0, int(part), "") if part.isdecimal() else (1, 0, part) for part in cat_id.split("."))


def pick_cause(skills: Iterable[dict]) -> Optional[str]:
    """One skill name: the most recently updated real skill; ties go to the lowest cat_id.

    The placeholder category 0.0.0.0.0 (GENERAL_CATEGORY) and skills without a
    category name are skipped. None when nothing is left.
    """
    candidates = []
    for skill in skills:
        cat_id = _clean_id(skill.get("cat_id"))
        cat_name = _clean_text(skill.get("cat_name"))
        if cat_id is None or cat_name is None:
            continue
        if cat_id == PLACEHOLDER_CAT_ID or cat_name.strip().upper() == PLACEHOLDER_CAT_NAME:
            continue
        candidates.append((cat_id, cat_name, _to_datetime(skill.get("last_updated_at"))))
    if not candidates:
        return None
    candidates.sort(key=lambda item: _cat_id_order(item[0]))
    # Stable sort: among equal timestamps the lowest cat_id stays first; no timestamp sorts last.
    candidates.sort(key=lambda item: (item[2] is not None, item[2] or datetime.min), reverse=True)
    return candidates[0][1]


def build_location(city_name, country_code) -> Optional[str]:
    """Location as "City, CODE"; only the city or only the code if one is missing; None if both are."""
    parts = [text.strip() for text in (_clean_text(city_name), _clean_text(country_code)) if text is not None]
    return ", ".join(parts) if parts else None


def average_rating(ratings: Iterable) -> Optional[float]:
    """Average of the mapped stars, rounded half up to 1 decimal; None when no rating maps."""
    stars = [
        RATING_STARS[value.strip().upper()]
        for value in ratings
        if isinstance(value, str) and value.strip().upper() in RATING_STARS
    ]
    if not stars:
        return None
    mean = Decimal(sum(stars)) / Decimal(len(stars))
    return float(mean.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


# --------------------------------------------------------------------------- #
# Data loading: the only place that reads tables
# --------------------------------------------------------------------------- #
# Table names as given in issue #717. The schema workbook uses some older names
# (request, country, help_categories, volunteer_rating); if the live schema differs,
# change the names here and nowhere else.
TABLES = {
    "requests": "requests",
    "users": "users",
    "volunteer_details": "volunteer_details",
    "countries": "countries",
    "user_skills": "user_skills",
    "help_category": "help_category",
    "volunteers_assigned": "volunteers_assigned",
    "volunteer_ratings": "volunteer_ratings",
}

_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


class PostgresDataSource:
    """Reads from PostgreSQL. Each query names its columns; no sensitive column is selected."""

    def __init__(self, connection, schema: str):
        self._connection = connection
        self._schema = schema

    def _table(self, name: str) -> str:
        """Schema-qualified table name."""
        return f"{self._schema}.{TABLES[name]}"

    def _rows(self, sql: str, params: Sequence = ()) -> List[dict]:
        """Run one parameterized query and return its rows as dicts."""
        with self._connection.cursor() as cursor:
            cursor.execute(sql, params)
            columns = [column[0] for column in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def get_request(self, request_id: str) -> Optional[dict]:
        """The request's lead volunteer and beneficiary, or None if it does not exist."""
        rows = self._rows(
            f"SELECT req_id, lead_volunteer_id, beneficiary_id "
            f"FROM {self._table('requests')} WHERE req_id = %s LIMIT 1",
            (request_id,),
        )
        return rows[0] if rows else None

    def get_volunteers(self) -> List[dict]:
        """Users with a volunteer_details row: names, contact, status, city and country code."""
        return self._rows(
            f"""
            SELECT u.user_id, u.user_status_id, u.full_name, u.first_name, u.last_name,
                   u.primary_email_address, u.primary_phone_number, u.city_name,
                   c.country_code
            FROM {self._table('users')} AS u
            JOIN {self._table('volunteer_details')} AS vd ON vd.user_id = u.user_id
            LEFT JOIN {self._table('countries')} AS c ON c.country_id = u.country_id
            """
        )

    def get_skills(self, user_ids: Sequence[str]) -> List[dict]:
        """Skills with their category names, for these volunteers."""
        if not user_ids:
            return []
        return self._rows(
            f"""
            SELECT us.user_id, us.cat_id::text AS cat_id, hc.cat_name, us.last_updated_at
            FROM {self._table('user_skills')} AS us
            JOIN {self._table('help_category')} AS hc ON hc.cat_id::text = us.cat_id::text
            WHERE us.user_id = ANY(%s)
            """,
            (list(user_ids),),
        )

    def get_ratings(self, user_ids: Sequence[str]) -> List[dict]:
        """Rating values (text) for these volunteers."""
        if not user_ids:
            return []
        return self._rows(
            f"SELECT user_id, rating::text AS rating "
            f"FROM {self._table('volunteer_ratings')} WHERE user_id = ANY(%s)",
            (list(user_ids),),
        )

    def get_assigned_ids(self, request_id: str, user_ids: Sequence[str]) -> Set[str]:
        """Which of these volunteers already have a volunteers_assigned row for the request."""
        if not user_ids:
            return set()
        rows = self._rows(
            f"SELECT DISTINCT volunteer_id FROM {self._table('volunteers_assigned')} "
            f"WHERE req_id = %s AND volunteer_id = ANY(%s)",
            (request_id, list(user_ids)),
        )
        return {_clean_id(row["volunteer_id"]) for row in rows} - {None}

    def close(self) -> None:
        """Close the database connection."""
        self._connection.close()


class CsvDataSource:
    """Reads one CSV per table from a folder (USE_MOCK_DATA=true, local testing only)."""

    FILES = {
        "requests": ("requests.csv",),
        "users": ("users.csv",),
        "volunteer_details": ("volunteer_details.csv",),
        "countries": ("countries.csv",),
        "user_skills": ("user_skills.csv",),
        "help_category": ("help_category.csv", "help_categories.csv"),
        "volunteers_assigned": ("volunteers_assigned.csv",),
        "volunteer_ratings": ("volunteer_ratings.csv",),
    }
    MISSING = ("", "NULL", "null")

    def __init__(self, data_dir: str):
        self._data_dir = data_dir

    def _read(self, table: str, columns: Sequence[str]) -> List[dict]:
        """Rows of one table, keeping only the named columns ("" and NULL become None)."""
        names = self.FILES[table]
        path = next(
            (os.path.join(self._data_dir, name) for name in names
             if os.path.exists(os.path.join(self._data_dir, name))),
            None,
        )
        if path is None:
            raise DataSourceError(f"{names[0]} not found in the mock data folder")
        with open(path, newline="", encoding="utf-8-sig") as handle:
            reader = csv.reader(handle)
            header = [name.strip() for name in next(reader, [])]
            missing = [column for column in columns if column not in header]
            if missing:
                raise DataSourceError(f"{os.path.basename(path)} is missing column(s): {', '.join(missing)}")
            positions = [header.index(column) for column in columns]
            rows = []
            for record in reader:
                if not any(cell.strip() for cell in record):
                    continue
                rows.append({
                    column: (record[position] if position < len(record) else None)
                    for column, position in zip(columns, positions)
                })
        for row in rows:
            for column, value in row.items():
                if value is not None and value.strip() in self.MISSING:
                    row[column] = None
        return rows

    def get_request(self, request_id: str) -> Optional[dict]:
        """The request's lead volunteer and beneficiary, or None if it does not exist."""
        for row in self._read("requests", ("req_id", "lead_volunteer_id", "beneficiary_id")):
            if _clean_id(row["req_id"]) == request_id:
                return row
        return None

    def get_volunteers(self) -> List[dict]:
        """Users with a volunteer_details row: names, contact, status, city and country code."""
        volunteer_ids = {_clean_id(row["user_id"]) for row in self._read("volunteer_details", ("user_id",))}
        country_codes = {
            _clean_id(row["country_id"]): row["country_code"]
            for row in self._read("countries", ("country_id", "country_code"))
        }
        volunteers = []
        columns = (
            "user_id", "user_status_id", "full_name", "first_name", "last_name",
            "primary_email_address", "primary_phone_number", "city_name", "country_id",
        )
        for row in self._read("users", columns):
            if _clean_id(row["user_id"]) in volunteer_ids:
                row["country_code"] = country_codes.get(_clean_id(row.pop("country_id")))
                volunteers.append(row)
        return volunteers

    def get_skills(self, user_ids: Sequence[str]) -> List[dict]:
        """Skills with their category names, for these volunteers."""
        wanted = set(user_ids)
        if not wanted:
            return []
        names = {
            _clean_id(row["cat_id"]): row["cat_name"]
            for row in self._read("help_category", ("cat_id", "cat_name"))
        }
        skills = []
        for row in self._read("user_skills", ("user_id", "cat_id", "last_updated_at")):
            cat_id = _clean_id(row["cat_id"])
            if _clean_id(row["user_id"]) in wanted and cat_id in names:
                skills.append({**row, "cat_id": cat_id, "cat_name": names[cat_id]})
        return skills

    def get_ratings(self, user_ids: Sequence[str]) -> List[dict]:
        """Rating values (text) for these volunteers."""
        wanted = set(user_ids)
        return [
            row for row in self._read("volunteer_ratings", ("user_id", "rating"))
            if _clean_id(row["user_id"]) in wanted
        ]

    def get_assigned_ids(self, request_id: str, user_ids: Sequence[str]) -> Set[str]:
        """Which of these volunteers already have a volunteers_assigned row for the request."""
        wanted = set(user_ids)
        return {
            _clean_id(row["volunteer_id"])
            for row in self._read("volunteers_assigned", ("req_id", "volunteer_id"))
            if _clean_id(row["req_id"]) == request_id and _clean_id(row["volunteer_id"]) in wanted
        }

    def close(self) -> None:
        """Nothing to close for CSV files."""


def _connection_settings() -> dict:
    """psycopg2 connection settings from DB_* variables (local) or SSM (deployed)."""
    if os.environ.get("DB_HOST"):
        return {
            "host": os.environ["DB_HOST"],
            "port": os.environ.get("DB_PORT", "5432"),
            "dbname": os.environ.get("DB_NAME", ""),
            "user": os.environ.get("DB_USER", ""),
            "password": os.environ.get("DB_PASSWORD", ""),
            "connect_timeout": 10,
        }
    import boto3  # deployed mode only

    ssm = boto3.client("ssm", region_name=os.environ.get("SSM_REGION") or DEFAULT_SSM_REGION)
    parameter = ssm.get_parameter(
        Name=os.environ.get("DB_SSM_PARAMETER") or DEFAULT_SSM_PARAMETER,
        WithDecryption=True,
    )
    credentials = json.loads(parameter["Parameter"]["Value"])
    return {
        "host": credentials["HOST"],
        "port": credentials["PORT"],
        "dbname": credentials["DATABASE NAME"],
        "user": credentials["USERNAME"],
        "password": credentials["PASSWORD"],
        "sslmode": "require",
        "connect_timeout": 10,
    }


def open_data_source():
    """The data source for this invocation: CSV files when USE_MOCK_DATA=true, otherwise PostgreSQL."""
    if os.environ.get("USE_MOCK_DATA", "false").strip().lower() == "true":
        return CsvDataSource(os.environ.get("MOCK_DATA_DIR") or DEFAULT_MOCK_DATA_DIR)
    schema = os.environ.get("DB_SCHEMA") or DEFAULT_SCHEMA
    if not _IDENTIFIER.fullmatch(schema):
        raise DataSourceError("DB_SCHEMA is not a valid schema name")
    try:
        import psycopg2
    except ImportError:
        raise DataSourceError("psycopg2 is not installed; install it or set USE_MOCK_DATA=true") from None
    connection = psycopg2.connect(**_connection_settings())
    connection.set_session(readonly=True, autocommit=True)
    return PostgresDataSource(connection, schema)


# --------------------------------------------------------------------------- #
# Search and handler
# --------------------------------------------------------------------------- #
def _group_by_user(rows: Iterable[dict]) -> Dict[str, List[dict]]:
    """Rows grouped by their user_id."""
    grouped: Dict[str, List[dict]] = {}
    for row in rows:
        user_id = _clean_id(row.get("user_id"))
        if user_id is not None:
            grouped.setdefault(user_id, []).append(row)
    return grouped


def search_volunteers(source, search: SearchRequest, request: dict, caller_id: str) -> List[dict]:
    """Active volunteers matching the search, minus the caller and the beneficiary.

    Sorted with exact matches first, then by name, then by volunteer_id.
    """
    step = SEARCH_FIELDS[search.search_field]
    excluded = {caller_id, _clean_id(request.get("beneficiary_id"))}
    seen: Set[str] = set()
    matches = []
    for volunteer in source.get_volunteers():
        volunteer_id = _clean_id(volunteer.get("user_id"))
        if volunteer_id is None or volunteer_id in seen:
            continue
        seen.add(volunteer_id)
        if volunteer_id in excluded or not _is_active(volunteer.get("user_status_id")):
            continue
        quality = step.match(volunteer, search.term)
        if quality is not None:
            matches.append((quality, volunteer_id, volunteer))

    def sort_key(match):
        """Exact before partial, then name (missing names last), then volunteer_id."""
        quality, volunteer_id, volunteer = match
        name = _clean_text(volunteer.get("full_name"))
        return quality, name is None, _normalize_name(name or ""), volunteer_id

    matches.sort(key=sort_key)
    ids = [volunteer_id for _, volunteer_id, _ in matches]
    skills = _group_by_user(source.get_skills(ids))
    ratings = _group_by_user(source.get_ratings(ids))
    assigned = source.get_assigned_ids(search.request_id, ids)

    return [
        {
            "volunteer_id": volunteer_id,
            "name": _clean_text(volunteer.get("full_name")),
            "cause": pick_cause(skills.get(volunteer_id, [])),
            "location": build_location(volunteer.get("city_name"), volunteer.get("country_code")),
            "rating": average_rating(row.get("rating") for row in ratings.get(volunteer_id, [])),
            "phone": _clean_text(volunteer.get("primary_phone_number")),
            "email": _clean_text(volunteer.get("primary_email_address")),
            "already_assigned": volunteer_id in assigned,
        }
        for _, volunteer_id, volunteer in matches
    ]


def lambda_handler(event, context):
    """Lambda entry point: identify the caller, validate the body, confirm the lead, then search.

    The caller is checked first so an unauthenticated call never reaches the database.
    """
    try:
        caller_id = get_caller_id(event)
        search = validate_search_request(parse_body(event))
        source = open_data_source()
        try:
            request = source.get_request(search.request_id)
            authorize_lead(request, caller_id)
            volunteers = search_volunteers(source, search, request, caller_id)
        finally:
            source.close()
        logger.info("Volunteer search done: search_field=%s total=%d", search.search_field, len(volunteers))
        return build_response(200, {
            "request_id": search.request_id,
            "search_field": search.search_field,
            "query": search.query,
            "total": len(volunteers),
            "volunteers": volunteers,
        })
    except ApiError as error:
        logger.info("Volunteer search rejected: status=%d", error.status_code)
        return build_response(error.status_code, {"error": error.message})
    except DataSourceError as error:
        logger.error("Volunteer search data source problem: %s", error)
        return build_response(500, {"error": MESSAGES["internal"]})
    except Exception as error:  # never return a raw traceback or log query text
        logger.error("Volunteer search failed: %s", type(error).__name__)
        return build_response(500, {"error": MESSAGES["internal"]})
