"""
Volunteer search API for Dashboard -> Request Details -> Volunteers (#717).
"""
#region Imports and Logging
import csv # for local CSV mock data loading
import json # for JSON body parsing and response building
import logging # for logging
import math # for math.isnan()
import os # for environment variables
import re # for regular expressions
from datetime import datetime, timezone # for datetime and timezone
from decimal import Decimal, ROUND_HALF_UP # for decimal rounding

try:
    import psycopg2 # for PostgreSQL database connection
except ImportError:  # keeps local USE_MOCK_DATA=true runnable without psycopg2
    psycopg2 = None

try:
    import boto3 # for AWS SSM parameter store access
except ImportError:  # optional SSM fallback for AWS Lambda environments
    boto3 = None

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
#endregion

#region Constants
CORS_HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,Authorization",
    "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
}

ACTIVE_USER_STATUS_ID = 1
PLACEHOLDER_CAT_IDS = frozenset({"0.0.0.0.0"})
MIN_NAME_LENGTH = 3
MIN_PHONE_DIGITS = 7
PHONE_MATCH_DIGITS = 10

RATING_TO_STARS = {
    "POOR": 1,
    "BELOW_AVERAGE": 2,
    "AVERAGE": 3,
    "GOOD": 4,
    "EXCELLENT": 5,
}

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
SCHEMA_REGEX = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

# Authorizer claim keys inspected in priority order when CALLER_ID_CLAIM is unset.
DEFAULT_CALLER_CLAIMS = (
    "user_id",
    "custom:user_id",
    "userId",
    "custom:userId",
    "sub",
)

LEAD_ONLY_MESSAGE = "Only the lead volunteer for this request can search for volunteers"
DEFAULT_DB_SCHEMA = "virginia_dev_saayam_rdbms"
DEFAULT_SSM_PARAM = "/dev/saayam/db/Virginia/Analytics/user"
DEFAULT_MOCK_DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mock_data")

# Explicit allowlist of every table and non-sensitive column this API may read.
ALLOWED_COLUMNS = {
    "requests": ("req_id", "lead_volunteer_id", "beneficiary_id"),
    "volunteer_details": ("user_id",),
    "users": (
        "user_id",
        "user_status_id",
        "full_name",
        "first_name",
        "last_name",
        "primary_email_address",
        "primary_phone_number",
        "city_name",
        "country_id",
    ),
    "countries": ("country_id", "country_code"),
    "user_skills": ("user_id", "cat_id", "last_updated_at"),
    "help_category": ("cat_id", "cat_name"),
    "volunteers_assigned": ("req_id", "volunteer_id"),
    "volunteer_ratings": ("user_id", "rating"),
}

# Canonical names come from issue #717; aliases cover legacy schema naming in this repo.
TABLE_ALIASES = {
    "requests": ("requests", "request"),
    "volunteer_details": ("volunteer_details",),
    "users": ("users",),
    "countries": ("countries", "country"),
    "user_skills": ("user_skills",),
    "help_category": ("help_category", "help_categories"),
    "volunteers_assigned": ("volunteers_assigned",),
    "volunteer_ratings": ("volunteer_ratings", "volunteer_rating"),
}

COLUMN_ALIASES = {
    ("requests", "req_id"): ("req_id", "request_id"),
    ("volunteers_assigned", "req_id"): ("req_id", "request_id"),
    ("user_skills", "last_updated_at"): ("last_updated_at", "last_update_date"),
}

#endregion

#region ApiError Class
class ApiError(Exception):
    """Expected API error mapped directly to an HTTP status code and JSON body."""

    def __init__(self, status_code, message):
        super().__init__(message)
        self.status_code = status_code
        self.message = message

#endregion

#region Value Normalization Helpers
# helpers to normalize values for consistent comparison and processing:
# 1. clean_text: convert missing, blank, or NaN values to None
# 2. normalize_name: collapse internal whitespace and casefold for case-insensitive name matching
# 3. digits_only: strip all non-ASCII-digit characters for phone number comparison
# 4. parse_int: parse an integer status/id value, returning None if invalid
# 5. parse_timestamp: parse datetime or ISO timestamp text to naive UTC datetime; None on failure
# 6. cat_id_sort_key: sort hierarchical category IDs numerically by segment (e.g. 3.3.2 < 3.3.10) 
# we are using this method as a tiebraker when picking the latest skill/cause for a volunteer, but if the skills have same timestamps
# , we will use this method to sort the categories.
# these helpers are used in the data-loading layer to ensure consistent data processing.

def clean_text(value):
    """Return value as stored, converting missing, blank, or NaN values to None."""
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    text = value if isinstance(value, str) else str(value)
    return text if text.strip() else None

def normalize_name(value):
    """Collapse internal whitespace and casefold for case-insensitive name matching."""
    text = clean_text(value)
    return " ".join(text.split()).casefold() if text is not None else ""

def digits_only(value):
    """Strip all non-ASCII-digit characters for phone number comparison."""
    return re.sub(r"[^0-9]", "", value or "")

def parse_int(value):
    """Parse an integer status/id value, returning None if invalid."""
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None

def parse_timestamp(value):
    """Parse datetime or ISO timestamp text to naive UTC datetime; None on failure."""
    if isinstance(value, datetime):
        dt = value
    else:
        text = clean_text(value)
        if text is None:
            return None
        normalized = text.strip().replace("Z", "+00:00")
        if re.search(r"[+-]\d{2}$", normalized):
            normalized += ":00"
        try:
            dt = datetime.fromisoformat(normalized)
        except ValueError:
            return None
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt

def cat_id_sort_key(cat_id):
    """Sort hierarchical category IDs numerically by segment (e.g. 3.3.2 < 3.3.10)."""
    return tuple(
        (0, int(part), "") if part.isdigit() else (1, 0, part)
        for part in str(cat_id).split(".")
    )
#endregion

#region Validation & Caller Authorization
# this is the region of methods that are used to validate the input and authorize the caller.
# The methods being used are the following:
# 1. build_response: build the standard analytics Lambda HTTP envelope with CORS headers from the CORS_HEADERS constant
# 2. is_preflight_request: return True if the Lambda event represents a CORS OPTIONS preflight
# 3. parse_body: parse the API Gateway JSON string body or object body; empty body raises 400
# 4. validate_name_query: validate name search query: must have at least 3 non-whitespace characters
# 5. validate_email_query: validate email search query: must match standard email syntax
# 6. validate_phone_query: validate phone search query: must contain at least 7 digits
# 7. validate_input: validate request_id, search_field, and field-specific query once up front
# 8. get_caller_id: extract caller user_id strictly from API Gateway authorizer context (401 if absent)
# 9. authorize_lead: verify request exists (400) and caller equals lead_volunteer_id (403)

def build_response(status_code, payload):
    """Return the standard analytics Lambda HTTP envelope with CORS headers."""
    return {
        "statusCode": status_code,
        "headers": CORS_HEADERS,
        "body": json.dumps(payload, allow_nan=False),
    }

def is_preflight_request(event):
    """Return True if the Lambda event represents a CORS OPTIONS preflight."""
    if not isinstance(event, dict):
        return False
    method = event.get("httpMethod")
    request_context = event.get("requestContext")
    if isinstance(request_context, dict):
        http_info = request_context.get("http")
        if isinstance(http_info, dict) and "method" in http_info:
            method = http_info.get("method")
    return isinstance(method, str) and method.upper() == "OPTIONS"

def parse_body(event):
    """Parse API Gateway JSON string body or object body; empty body raises 400."""
    if not isinstance(event, dict):
        raise ApiError(400, "Request body is required")

    if "body" in event:
        raw_body = event["body"]
    else:
        raw_body = {
            key: value
            for key, value in event.items()
            if key not in ("requestContext", "headers", "httpMethod", "queryStringParameters")
        }

    if raw_body is None:
        raise ApiError(400, "Request body is required")

    if isinstance(raw_body, str):
        if not raw_body.strip():
            raise ApiError(400, "Request body is required")
        try:
            parsed = json.loads(raw_body)
        except (json.JSONDecodeError, ValueError, RecursionError):
            raise ApiError(400, "Request body must be valid JSON") from None
    else:
        parsed = raw_body

    if not isinstance(parsed, dict):
        raise ApiError(400, "Request body must be a JSON object")
    if not parsed:
        raise ApiError(400, "Request body is required")

    return parsed

def validate_name_query(query):
    """Validate name search query: must have at least 3 non-whitespace characters."""
    cleaned = " ".join(query.split())
    if len(cleaned) < MIN_NAME_LENGTH:
        raise ApiError(400, f"Name query must contain at least {MIN_NAME_LENGTH} characters")
    return cleaned

def validate_email_query(query):
    """Validate email search query: must match standard email syntax."""
    cleaned = query.strip()
    if not EMAIL_REGEX.fullmatch(cleaned):
        raise ApiError(400, "query must be a valid email address")
    return cleaned

def validate_phone_query(query):
    """Validate phone search query: must contain at least 7 digits."""
    cleaned = query.strip()
    if len(digits_only(cleaned)) < MIN_PHONE_DIGITS:
        raise ApiError(400, f"Phone query must contain at least {MIN_PHONE_DIGITS} digits")
    return cleaned

def validate_input(body):
    """Validate request_id, search_field, and field-specific query once up front."""
    request_id = body.get("request_id")
    if not isinstance(request_id, str) or not request_id.strip():
        raise ApiError(400, "request_id is required")
    request_id = request_id.strip()

    raw_field = body.get("search_field")
    if not isinstance(raw_field, str):
        raise ApiError(400, "search_field must be name, email or phone")
    search_field = raw_field.strip().lower()
    if search_field not in SEARCH_STEPS:
        raise ApiError(400, "search_field must be name, email or phone")

    query = body.get("query")
    if not isinstance(query, str) or not query.strip():
        raise ApiError(400, "query is required")

    validated_query = SEARCH_STEPS[search_field]["validate"](query)
    return request_id, search_field, validated_query

def get_caller_id(event):
    """Extract caller user_id strictly from API Gateway authorizer context (401 if absent)."""
    if not isinstance(event, dict):
        raise ApiError(401, "Missing or invalid caller")

    request_context = event.get("requestContext")
    authorizer = request_context.get("authorizer") if isinstance(request_context, dict) else None
    if not isinstance(authorizer, dict):
        raise ApiError(401, "Missing or invalid caller")

    claim_sources = []
    claims = authorizer.get("claims")
    if isinstance(claims, dict):
        claim_sources.append(claims)
    jwt_block = authorizer.get("jwt")
    if isinstance(jwt_block, dict) and isinstance(jwt_block.get("claims"), dict):
        claim_sources.append(jwt_block["claims"])
    lambda_block = authorizer.get("lambda")
    if isinstance(lambda_block, dict):
        claim_sources.append(lambda_block)
    claim_sources.append(authorizer)

    configured_claim = os.environ.get("CALLER_ID_CLAIM")
    claim_keys = (configured_claim.strip(),) if configured_claim and configured_claim.strip() else DEFAULT_CALLER_CLAIMS

    for key in claim_keys:
        for source in claim_sources:
            value = source.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()

    raise ApiError(401, "Missing or invalid caller")

def authorize_lead(request_row, caller_id):
    """Verify request exists (400) and caller equals lead_volunteer_id (403)."""
    if request_row is None:
        raise ApiError(400, "Request does not exist")

    lead_id = clean_text(request_row.get("lead_volunteer_id"))
    if lead_id is None or lead_id.strip() != caller_id:
        raise ApiError(403, LEAD_ONLY_MESSAGE)

    beneficiary_id = clean_text(request_row.get("beneficiary_id"))
    return beneficiary_id.strip() if beneficiary_id is not None else None

#endregion

#region Isolated Data-Loading Layer (strict non-sensitive column projection)

# this is the region of methods that are used to load the data from the database or the local CSV files.
# The classes being used are the following:
# 1. MockDataSource: load the data from the local CSV files
# 2. PostgresDataSource: load the data from the PostgreSQL database
# the functions being used are the following:
# 1. _load_db_config_from_ssm: fallback credential loader matching sibling analytics Lambdas via AWS SSM
# 2. _resolve_db_connection_params: read PostgreSQL connection settings from env vars or SSM fallback
# 3. open_data_source: open the data source
class MockDataSource:
    # this class is used to load the data from the local CSV files.
    # the methods being used are the following:
    # 1. __init__: initialize the data directory
    # 2. close: no-op for interface parity with PostgresDataSource
    # 3. _resolve_csv_path: resolve the CSV path for the table
    # 4. _load_table: load the table from the CSV file
    # 5. get_request: return the lead_volunteer_id and beneficiary_id for the request_id
    # 6. get_eligible_volunteers: return the deduplicated active volunteers (user_status_id == 1) excluding caller/beneficiary
    # 7. get_skills_for_users: return the allowlisted skill rows with resolved help_category names for user_ids
    # 8. get_ratings_for_users: return the allowlisted volunteer rating values for user_ids
    # 9. get_assigned_volunteer_ids: return the subset of user_ids already assigned to request_id


    """Loads allowlisted columns from local per-table CSV files (local testing only)."""
    
    def __init__(self, data_dir):
        self.data_dir = data_dir
        self._cache = {}

    def close(self):
        """No-op for interface parity with PostgresDataSource."""

    def _resolve_csv_path(self, table_name):
        for candidate in TABLE_ALIASES[table_name]:
            path = os.path.join(self.data_dir, f"{candidate}.csv")
            if os.path.isfile(path):
                return path
        raise RuntimeError(f"Required mock CSV missing for table: {table_name}")

    def _load_table(self, table_name):
        if table_name in self._cache:
            return self._cache[table_name]

        path = self._resolve_csv_path(table_name)
        required_cols = ALLOWED_COLUMNS[table_name]

        with open(path, mode="r", newline="", encoding="utf-8") as csv_file:
            reader = csv.DictReader(csv_file)
            headers = set(reader.fieldnames or [])
            resolved_cols = {}
            missing = []
            for canonical_col in required_cols:
                aliases = COLUMN_ALIASES.get((table_name, canonical_col), (canonical_col,))
                matched = next((col for col in aliases if col in headers), None)
                if matched is None:
                    missing.append(canonical_col)
                else:
                    resolved_cols[canonical_col] = matched
            if missing:
                raise RuntimeError(
                    f"Mock table {table_name} missing required column(s): {', '.join(missing)}"
                )

            rows = []
            for raw_row in reader:
                projected = {}
                for canonical_col, source_col in resolved_cols.items():
                    raw_val = raw_row.get(source_col)
                    if raw_val is None or raw_val == "" or raw_val == "NULL":
                        projected[canonical_col] = None
                    else:
                        projected[canonical_col] = raw_val
                rows.append(projected)

        self._cache[table_name] = rows
        return rows

    def get_request(self, request_id):
        """Return lead_volunteer_id and beneficiary_id for request_id, or None."""
        for row in self._load_table("requests"):
            if clean_text(row.get("req_id")) == request_id:
                return {
                    "lead_volunteer_id": row.get("lead_volunteer_id"),
                    "beneficiary_id": row.get("beneficiary_id"),
                }
        return None

    def get_eligible_volunteers(self, excluded_user_ids):
        """Return deduplicated active volunteers (user_status_id == 1) excluding caller/beneficiary."""
        volunteer_ids = {
            clean_text(row.get("user_id")).strip()
            for row in self._load_table("volunteer_details")
            if clean_text(row.get("user_id")) is not None
        }
        country_codes = {}
        for row in self._load_table("countries"):
            cid = clean_text(row.get("country_id"))
            if cid is not None:
                country_codes[cid.strip()] = clean_text(row.get("country_code"))

        candidates = []
        seen_ids = set()
        for user in self._load_table("users"):
            raw_uid = clean_text(user.get("user_id"))
            if raw_uid is None:
                continue
            uid = raw_uid.strip()
            if uid in seen_ids or uid not in volunteer_ids or uid in excluded_user_ids:
                continue
            if parse_int(user.get("user_status_id")) != ACTIVE_USER_STATUS_ID:
                continue
            seen_ids.add(uid)
            cid = clean_text(user.get("country_id"))
            candidates.append(
                {
                    "user_id": uid,
                    "full_name": user.get("full_name"),
                    "first_name": user.get("first_name"),
                    "last_name": user.get("last_name"),
                    "primary_email_address": user.get("primary_email_address"),
                    "primary_phone_number": user.get("primary_phone_number"),
                    "city_name": user.get("city_name"),
                    "country_code": country_codes.get(cid.strip()) if cid is not None else None,
                }
            )
        return candidates

    def get_skills_for_users(self, user_ids):
        """Return allowlisted skill rows with resolved help_category names for user_ids."""
        if not user_ids:
            return []
        category_names = {}
        for row in self._load_table("help_category"):
            cat_id = clean_text(row.get("cat_id"))
            if cat_id is not None:
                category_names[cat_id.strip()] = clean_text(row.get("cat_name"))

        result = []
        for row in self._load_table("user_skills"):
            uid = clean_text(row.get("user_id"))
            cat_id = clean_text(row.get("cat_id"))
            if uid is None or cat_id is None:
                continue
            uid_key = uid.strip()
            cat_key = cat_id.strip()
            if uid_key in user_ids and cat_key in category_names:
                result.append(
                    {
                        "user_id": uid_key,
                        "cat_id": cat_key,
                        "cat_name": category_names[cat_key],
                        "last_updated_at": row.get("last_updated_at"),
                    }
                )
        return result

    def get_ratings_for_users(self, user_ids):
        """Return allowlisted volunteer rating values for user_ids."""
        if not user_ids:
            return []
        result = []
        for row in self._load_table("volunteer_ratings"):
            uid = clean_text(row.get("user_id"))
            if uid is not None and uid.strip() in user_ids:
                result.append({"user_id": uid.strip(), "rating": row.get("rating")})
        return result

    def get_assigned_volunteer_ids(self, request_id, user_ids):
        """Return the subset of user_ids already assigned to request_id."""
        if not user_ids:
            return set()
        assigned = set()
        for row in self._load_table("volunteers_assigned"):
            rid = clean_text(row.get("req_id"))
            vid = clean_text(row.get("volunteer_id"))
            if rid is not None and vid is not None:
                if rid.strip() == request_id and vid.strip() in user_ids:
                    assigned.add(vid.strip())
        return assigned

def _load_db_config_from_ssm():
    """Fallback credential loader matching sibling analytics Lambdas via AWS SSM."""
    if boto3 is None:
        raise RuntimeError("Database environment variables are not set and boto3 is unavailable")

    region = os.environ.get("AWS_REGION", "us-east-1")
    param_name = os.environ.get("DB_SSM_PARAM", DEFAULT_SSM_PARAM)
    ssm = boto3.client("ssm", region_name=region)
    response = ssm.get_parameter(Name=param_name, WithDecryption=True)
    raw_value = response["Parameter"]["Value"]

    try:
        parsed = json.loads(raw_value)
        if isinstance(parsed, dict) and "host" in parsed:
            return {
                "host": parsed["host"],
                "port": str(parsed.get("port", "5432")),
                "dbname": parsed.get("dbname") or parsed.get("database"),
                "user": parsed["user"],
                "password": parsed["password"],
            }
    except json.JSONDecodeError:
        pass

    lines = [line.strip() for line in raw_value.splitlines() if line.strip()]
    return {
        "host": lines[1].split()[1][1:-2],
        "user": lines[2].split()[1][1:-2],
        "password": lines[3].split()[1][1:-2],
        "dbname": lines[4].split()[2][1:-2],
        "port": str(int(lines[5].split()[1][:-1])),
    }

def _resolve_db_connection_params():
    """Read PostgreSQL connection settings from env vars or SSM fallback."""
    if os.environ.get("DB_HOST"):
        return {
            "host": os.environ["DB_HOST"],
            "port": os.environ.get("DB_PORT", "5432"),
            "dbname": os.environ["DB_NAME"],
            "user": os.environ["DB_USER"],
            "password": os.environ["DB_PASSWORD"],
        }
    return _load_db_config_from_ssm()

class PostgresDataSource:
    """Read-only PostgreSQL data loader with explicit column projections."""

    def __init__(self):
        if psycopg2 is None:
            raise RuntimeError("psycopg2 is not installed; install it or set USE_MOCK_DATA=true")

        schema = os.environ.get("DB_SCHEMA", DEFAULT_DB_SCHEMA)
        if not SCHEMA_REGEX.fullmatch(schema):
            raise RuntimeError("Invalid DB_SCHEMA configuration")
        self.schema = schema

        params = _resolve_db_connection_params()
        self.conn = psycopg2.connect(connect_timeout=10, **params)
        self.conn.set_session(readonly=True, isolation_level="REPEATABLE READ", autocommit=False)
        with self.conn.cursor() as cur:
            cur.execute("SET statement_timeout = '15s'")

        self._table_columns = self._inspect_schema_metadata()

    def close(self):
        """Release the database connection."""
        if self.conn is not None:
            self.conn.close()
            self.conn = None

    def _inspect_schema_metadata(self):
        candidate_tables = [name for aliases in TABLE_ALIASES.values() for name in aliases]
        with self.conn.cursor() as cur:
            cur.execute(
                """
                SELECT table_name, column_name
                FROM information_schema.columns
                WHERE table_schema = %s
                  AND table_name = ANY(%s)
                """,
                (self.schema, candidate_tables),
            )
            metadata = {}
            for table_name, column_name in cur.fetchall():
                metadata.setdefault(table_name, set()).add(column_name)
        return metadata

    def _resolve_table(self, logical_name):
        for candidate in TABLE_ALIASES[logical_name]:
            if candidate in self._table_columns:
                return candidate, f'"{self.schema}"."{candidate}"'
        raise RuntimeError(f"Required table missing in schema: {logical_name}")

    def _resolve_column(self, logical_table, logical_col):
        actual_table, _ = self._resolve_table(logical_table)
        aliases = COLUMN_ALIASES.get((logical_table, logical_col), (logical_col,))
        for candidate in aliases:
            if candidate in self._table_columns[actual_table]:
                return candidate
        raise RuntimeError(f"Required column missing on {logical_table}: {logical_col}")

    def _fetch_dicts(self, sql, params):
        with self.conn.cursor() as cur:
            cur.execute(sql, params)
            columns = [desc[0] for desc in cur.description]
            return [dict(zip(columns, row)) for row in cur.fetchall()]

    def get_request(self, request_id):
        """Return lead_volunteer_id and beneficiary_id for request_id, or None."""
        _, requests_tbl = self._resolve_table("requests")
        req_col = self._resolve_column("requests", "req_id")
        rows = self._fetch_dicts(
            f"SELECT lead_volunteer_id, beneficiary_id FROM {requests_tbl} WHERE {req_col} = %s LIMIT 1",
            (request_id,),
        )
        return rows[0] if rows else None

    def get_eligible_volunteers(self, excluded_user_ids):
        """Return active volunteers (user_status_id = 1) with a volunteer_details row."""
        _, users_tbl = self._resolve_table("users")
        _, vd_tbl = self._resolve_table("volunteer_details")
        _, countries_tbl = self._resolve_table("countries")

        excluded_list = sorted(excluded_user_ids)
        sql = f"""
            SELECT u.user_id,
                   u.full_name,
                   u.first_name,
                   u.last_name,
                   u.primary_email_address,
                   u.primary_phone_number,
                   u.city_name,
                   c.country_code
            FROM {users_tbl} u
            LEFT JOIN {countries_tbl} c ON c.country_id = u.country_id
            WHERE u.user_status_id = %s
              AND EXISTS (
                  SELECT 1
                  FROM {vd_tbl} vd
                  WHERE vd.user_id = u.user_id
              )
              AND NOT (u.user_id = ANY(%s))
        """
        return self._fetch_dicts(sql, (ACTIVE_USER_STATUS_ID, excluded_list))

    def get_skills_for_users(self, user_ids):
        """Return allowlisted skill rows joined to help_category for user_ids."""
        if not user_ids:
            return []
        _, skills_tbl = self._resolve_table("user_skills")
        _, cat_tbl = self._resolve_table("help_category")
        updated_col = self._resolve_column("user_skills", "last_updated_at")
        sql = f"""
            SELECT us.user_id,
                   us.cat_id::text AS cat_id,
                   hc.cat_name,
                   us.{updated_col} AS last_updated_at
            FROM {skills_tbl} us
            JOIN {cat_tbl} hc ON hc.cat_id::text = us.cat_id::text
            WHERE us.user_id = ANY(%s)
        """
        return self._fetch_dicts(sql, (sorted(user_ids),))

    def get_ratings_for_users(self, user_ids):
        """Return allowlisted volunteer ratings for user_ids."""
        if not user_ids:
            return []
        _, ratings_tbl = self._resolve_table("volunteer_ratings")
        sql = f"""
            SELECT vr.user_id,
                   vr.rating::text AS rating
            FROM {ratings_tbl} vr
            WHERE vr.user_id = ANY(%s)
        """
        return self._fetch_dicts(sql, (sorted(user_ids),))

    def get_assigned_volunteer_ids(self, request_id, user_ids):
        """Return the set of user_ids already assigned to request_id."""
        if not user_ids:
            return set()
        _, assigned_tbl = self._resolve_table("volunteers_assigned")
        req_col = self._resolve_column("volunteers_assigned", "req_id")
        sql = f"""
            SELECT va.volunteer_id
            FROM {assigned_tbl} va
            WHERE va.{req_col} = %s
              AND va.volunteer_id = ANY(%s)
        """
        rows = self._fetch_dicts(sql, (request_id, sorted(user_ids)))
        return {clean_text(row["volunteer_id"]).strip() for row in rows if clean_text(row.get("volunteer_id"))}

def open_data_source():
    """Instantiate the configured data source (mock CSVs or PostgreSQL)."""
    if os.environ.get("USE_MOCK_DATA", "false").strip().lower() == "true":
        data_dir = os.environ.get("MOCK_DATA_DIR", DEFAULT_MOCK_DATA_DIR)
        return MockDataSource(data_dir)
    return PostgresDataSource()
#endregion

#region Search Steps
# this is the region of methods that are used to search the data.
# The methods being used are the following:
# 1. search_by_name: search by name
# 2. search_by_email: search by email
# 3. search_by_phone: search by phone
# SEARCH_STEPS is a dictionary of the search steps which is used to organize and dispatch the search steps by the search_field.

def search_by_name(candidates, query):
    """Case-insensitive prefix match on full_name, first_name, or last_name.

    Returns ``[(candidate, match_rank), ...]`` where lower ``match_rank`` sorts first:
    0 = exact full_name, 1 = exact first_name/last_name, 2 = prefix match.
    """
    target = normalize_name(query)
    matches = []
    for candidate in candidates:
        full_norm = normalize_name(candidate.get("full_name"))
        first_norm = normalize_name(candidate.get("first_name"))
        last_norm = normalize_name(candidate.get("last_name"))
        parts = [name for name in (full_norm, first_norm, last_norm) if name]
        if not any(name.startswith(target) for name in parts):
            continue
        if full_norm == target:
            rank = 0
        elif target in (first_norm, last_norm):
            rank = 1
        else:
            rank = 2
        matches.append((candidate, rank))
    return matches


def search_by_email(candidates, query):
    """Case-insensitive exact match on primary_email_address."""
    target = query.strip().casefold()
    matches = []
    for candidate in candidates:
        stored = clean_text(candidate.get("primary_email_address"))
        if stored is not None and stored.strip().casefold() == target:
            matches.append((candidate, 0))
    return matches


def search_by_phone(candidates, query):
    """Digits-only phone match using up to the last 10 digits.

    Rank 0 = exact full-digit match, 1 = exact last-10-digit match, 2 = 7-9 digit suffix.
    """
    query_digits = digits_only(query)
    suffix = query_digits[-PHONE_MATCH_DIGITS:]
    matches = []
    for candidate in candidates:
        stored_digits = digits_only(clean_text(candidate.get("primary_phone_number")))
        if not stored_digits or not stored_digits.endswith(suffix):
            continue
        if stored_digits == query_digits:
            rank = 0
        elif len(suffix) == PHONE_MATCH_DIGITS and stored_digits[-PHONE_MATCH_DIGITS:] == suffix:
            rank = 1
        else:
            rank = 2
        matches.append((candidate, rank))
    return matches


SEARCH_STEPS = {
    "name": {"validate": validate_name_query, "search": search_by_name},
    "email": {"validate": validate_email_query, "search": search_by_email},
    "phone": {"validate": validate_phone_query, "search": search_by_phone},
}
#endregion

#region Core Methods for Volunteer Search
# this reagion has the core methods handling the search results.
# The methods being used are the following:
# 1. pick_cause: Select one non-placeholder skill name (latest last_updated_at, tie-broken by cat_id).
# 2. build_location: Build 'City, CountryCode', handling a missing city or country gracefully.
# 3. compute_rating: Map rating text to 1-5 stars, average to 1 decimal place, or return None.
# 4. enrich_and_sort_volunteers: Enrich matched volunteers with cause, location, rating, and assignment status.

def pick_cause(skills):
    """Select one non-placeholder skill name (latest last_updated_at, tie-broken by cat_id)."""
    valid = []
    for skill in skills:
        cat_id = clean_text(skill.get("cat_id"))
        cat_name = clean_text(skill.get("cat_name"))
        if cat_id is None or cat_name is None:
            continue
        cat_id_clean = cat_id.strip()
        if cat_id_clean in PLACEHOLDER_CAT_IDS:
            continue
        valid.append((parse_timestamp(skill.get("last_updated_at")), cat_id_clean, cat_name.strip()))

    if not valid:
        return None

    dated = [item for item in valid if item[0] is not None]
    if dated:
        latest_ts = max(item[0] for item in dated)
        candidates = [item for item in dated if item[0] == latest_ts]
    else:
        candidates = valid

    best = min(candidates, key=lambda item: cat_id_sort_key(item[1]))
    return best[2]

def build_location(city_name, country_code):
    """Build 'City, CountryCode', handling a missing city or country gracefully."""
    city = clean_text(city_name)
    country = clean_text(country_code)
    parts = [part.strip() for part in (city, country) if part is not None]
    return ", ".join(parts) if parts else None

def compute_rating(raw_ratings):
    """Map rating text to 1-5 stars, average to 1 decimal place, or return None."""
    scores = []
    for raw in raw_ratings:
        text = clean_text(raw)
        if text is None:
            continue
        score = RATING_TO_STARS.get(text.strip().upper())
        if score is not None:
            scores.append(score)

    if not scores:
        return None

    mean_score = Decimal(sum(scores)) / Decimal(len(scores))
    return float(mean_score.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))

def enrich_and_sort_volunteers(data_source, request_id, matched_pairs):
    """Enrich matched volunteers with cause, location, rating, and assignment status."""
    if not matched_pairs:
        return []

    matched_ids = {candidate["user_id"] for candidate, _ in matched_pairs}

    skills_by_user = {}
    for skill in data_source.get_skills_for_users(matched_ids):
        skills_by_user.setdefault(skill["user_id"], []).append(skill)

    ratings_by_user = {}
    for row in data_source.get_ratings_for_users(matched_ids):
        ratings_by_user.setdefault(row["user_id"], []).append(row.get("rating"))

    assigned_ids = data_source.get_assigned_volunteer_ids(request_id, matched_ids)

    def sort_key(pair):
        candidate, match_rank = pair
        name = clean_text(candidate.get("full_name"))
        return (
            match_rank,
            name is None,
            normalize_name(name),
            str(candidate["user_id"]),
        )

    volunteers = []
    for candidate, _ in sorted(matched_pairs, key=sort_key):
        vid = candidate["user_id"]
        volunteers.append(
            {
                "volunteer_id": vid,
                "name": clean_text(candidate.get("full_name")),
                "cause": pick_cause(skills_by_user.get(vid, [])),
                "location": build_location(candidate.get("city_name"), candidate.get("country_code")),
                "rating": compute_rating(ratings_by_user.get(vid, [])),
                "phone": clean_text(candidate.get("primary_phone_number")),
                "email": clean_text(candidate.get("primary_email_address")),
                "already_assigned": vid in assigned_ids,
            }
        )
    return volunteers
#endregion

#region Lambda Handler
# this is the main method that is used to handle the Lambda request.
def lambda_handler(event, context):
    """Validate and authorize once, load eligible volunteers, search, and return JSON."""
    if is_preflight_request(event):
        return build_response(200, {})

    data_source = None
    try:
        # Step 1: Parse/validate input and authenticate caller once before any search
        body = parse_body(event)
        request_id, search_field, query = validate_input(body)
        caller_id = get_caller_id(event)

        # Step 2: Load request metadata and verify caller is lead_volunteer_id
        data_source = open_data_source()
        request_row = data_source.get_request(request_id)
        beneficiary_id = authorize_lead(request_row, caller_id)

        # Step 3: Load active eligible volunteers excluding caller and beneficiary
        excluded_ids = {caller_id}
        if beneficiary_id is not None:
            excluded_ids.add(beneficiary_id)
        candidates = data_source.get_eligible_volunteers(excluded_ids)

        # Step 4: Dispatch dedicated search step and enrich/sort matches
        matched_pairs = SEARCH_STEPS[search_field]["search"](candidates, query)
        volunteers = enrich_and_sort_volunteers(data_source, request_id, matched_pairs)

        return build_response(
            200,
            {
                "request_id": request_id,
                "search_field": search_field,
                "query": query,
                "total": len(volunteers),
                "volunteers": volunteers,
            },
        )

    except ApiError as exc:
        return build_response(exc.status_code, {"error": exc.message})

    except Exception as exc:
        # Privacy: log exception type only — never query text, contact details, or tokens.
        logger.error("Volunteer search failed: %s", type(exc).__name__)
        return build_response(500, {"error": "Internal server error"})

    finally:
        if data_source is not None:
            try:
                data_source.close()
            except Exception:
                pass

#region Local Testing
if __name__ == "__main__":
    # Local testing only: USE_MOCK_DATA=true MOCK_DATA_DIR=<csv folder>
    # Search text and contact details are masked in this printout for privacy.
    os.environ.setdefault("USE_MOCK_DATA", "true")

    demo_request_id = os.environ.get("DEMO_REQUEST_ID", "REQ-000-000-000-0818")
    demo_lead_id = os.environ.get("DEMO_LEAD_ID", "SID-00-000-000-000-000-100")
    demo_other_id = os.environ.get("DEMO_OTHER_USER_ID", "SID-00-000-000-000-000-309")

    def _event_for(body, caller=demo_lead_id):
        event = {"body": json.dumps(body) if isinstance(body, dict) else body}
        if caller:
            event["requestContext"] = {"authorizer": {"claims": {"user_id": caller}}}
        return event

    def _mask_volunteer(row):
        phone = row.get("phone")
        email = row.get("email")
        if phone:
            digits = digits_only(phone)
            row["phone"] = f"***{digits[-4:]}" if digits else "***"
        if email and "@" in email:
            local, domain = email.split("@", 1)
            row["email"] = f"{local[:1]}***@{domain}"
        elif email:
            row["email"] = "***"
        return row

    def _show(title, event):
        result = lambda_handler(event, None)
        body = json.loads(result["body"])
        if "query" in body:
            body["query"] = "<hidden>"
        for volunteer in body.get("volunteers", []):
            _mask_volunteer(volunteer)
        print(f"=== {title} ===")
        print(f"statusCode: {result['statusCode']}")
        print(json.dumps(body, indent=2))
        print()

    _show(
        "Search by name",
        _event_for({"request_id": demo_request_id, "search_field": "name", "query": "jennifer"}),
    )
    _show(
        "Search by email (mixed case)",
        _event_for(
            {
                "request_id": demo_request_id,
                "search_field": "email",
                "query": "Jennifer.Lee309@Example.com",
            }
        ),
    )
    _show(
        "Search by phone (formatted, last 10 digits)",
        _event_for(
            {
                "request_id": demo_request_id,
                "search_field": "phone",
                "query": "(763) 502-6781",
            }
        ),
    )
    _show(
        "No matches",
        _event_for({"request_id": demo_request_id, "search_field": "name", "query": "zzzz"}),
    )
    _show(
        "400 - name query shorter than 3 characters",
        _event_for({"request_id": demo_request_id, "search_field": "name", "query": "je"}),
    )
    _show(
        "401 - no caller",
        _event_for(
            {"request_id": demo_request_id, "search_field": "name", "query": "jennifer"},
            None,
        ),
    )
    _show(
        "403 - caller is not the lead",
        _event_for(
            {"request_id": demo_request_id, "search_field": "name", "query": "jennifer"},
            demo_other_id,
        ),
    )
#endregion