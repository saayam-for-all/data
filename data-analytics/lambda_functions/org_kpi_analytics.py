"""Organization Dashboard KPI cards (#708).

Returns total_organizations, total_collaborators, total_contributors and
avg_org_rating for each time window.
With no dates the response has 7D/30D/1Y/All and no Custom key.
If start_date and end_date are sent (YYYY-MM-DD, both inclusive), only Custom
is returned.
The country and organization_type filters apply to every window.
Bad input returns 400 with an error message; anything unexpected returns
500 {"error": "Internal server error"}.

Data comes from organizations.csv, states.csv and countries.csv in the
mock_data folder next to this file. No environment variables are needed.
"""

import base64
import json
import logging
import math
import os
import re
from datetime import date, datetime, timedelta, timezone

import pandas as pd

logger = logging.getLogger(__name__)

FIXED_BUCKETS = ("7D", "30D", "1Y", "All")
CUSTOM_BUCKET = "Custom"
ORGANIZATION_TYPES = ("non_profit", "for_profit")
ORG_TYPE_ALIASES = {"nonprofit": "non_profit", "forprofit": "for_profit"}
TRUE_VALUES = ("true", "t", "1", "yes")
ORG_COLUMNS = (
    "state_id", "org_type", "org_rating", "is_collaborator", "is_contributor", "created_at",
)
DATE_PATTERN = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
DATE_ERROR = "Invalid date format or start_date after end_date"
INTERNAL_ERROR = "Internal server error"
# Keys that mark an API Gateway event rather than a direct invocation payload
API_GATEWAY_KEYS = (
    "body", "httpMethod", "requestContext", "headers", "queryStringParameters",
    "routeKey", "isBase64Encoded",
)
MOCK_DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mock_data")

HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,Authorization",
    "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
}


class BadRequestError(ValueError):
    """Bad input in the request (400)."""


class DataSourceError(RuntimeError):
    """Missing file or column on our side (500, details are only logged)."""


# --------------------------------------------------------------------------- #
# Request parsing and validation
# --------------------------------------------------------------------------- #
def parse_event_body(event):
    """Get the request dict from an API Gateway event or a direct invocation payload."""
    if event is None:
        return {}
    if isinstance(event, dict) and any(key in event for key in API_GATEWAY_KEYS):
        body = event.get("body")
        if isinstance(body, str) and event.get("isBase64Encoded"):
            try:
                body = base64.b64decode(body, validate=True).decode("utf-8")
            except ValueError:
                raise BadRequestError("Request body is not valid JSON") from None
    else:
        body = event
    if body is None or (isinstance(body, str) and not body.strip()):
        return {}
    if isinstance(body, str):
        try:
            body = json.loads(body)
        except json.JSONDecodeError:
            raise BadRequestError("Request body is not valid JSON") from None
    if not isinstance(body, dict):
        raise BadRequestError("Request body must be a JSON object")
    return body


def normalize_country(value):
    """Uppercase and treat '_' as a space, e.g. 'united_states' -> 'UNITED STATES'."""
    return " ".join(str(value).replace("_", " ").split()).upper()


def normalize_org_type(value):
    """Lowercase and treat '-' and spaces like '_', so 'Non-Profit' == 'non_profit'."""
    normalized = re.sub(r"[\s\-_]+", "_", str(value).strip().lower())
    return ORG_TYPE_ALIASES.get(normalized, normalized)


def string_filter(body, key):
    """The raw filter value; None if missing or null, 400 if it isn't a string."""
    value = body.get(key)
    if value is not None and not isinstance(value, str):
        raise BadRequestError(f"{key} must be a string")
    return value


def parse_filters(body):
    """Returns (country, org_type), normalized. None means ALL."""
    country = normalize_country(string_filter(body, "country") or "")
    org_type = normalize_org_type(string_filter(body, "organization_type") or "")
    if org_type not in ORGANIZATION_TYPES + ("all", ""):
        raise BadRequestError("organization_type must be non_profit, for_profit or ALL")
    return (
        None if country in ("", "ALL") else country,
        None if org_type in ("", "all") else org_type,
    )


def is_blank(value):
    """Blank date: null or empty/whitespace string counts as not supplied."""
    return value is None or (isinstance(value, str) and not value.strip())


def parse_date(value):
    """Parse a YYYY-MM-DD string into a date."""
    if not isinstance(value, str) or not DATE_PATTERN.match(value.strip()):
        raise BadRequestError(DATE_ERROR)
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        raise BadRequestError(DATE_ERROR) from None


def parse_date_pair(body):
    """Returns (start, end), or None if neither start_date nor end_date was sent."""
    start, end = body.get("start_date"), body.get("end_date")
    start_blank, end_blank = is_blank(start), is_blank(end)
    if start_blank and end_blank:
        return None
    if start_blank or end_blank:
        raise BadRequestError(DATE_ERROR)
    start, end = parse_date(start), parse_date(end)
    if start > end:
        raise BadRequestError(DATE_ERROR)
    return start, end


# --------------------------------------------------------------------------- #
# Time windows
# --------------------------------------------------------------------------- #
def utc_today():
    """created_at is stored in UTC, so use the UTC date."""
    return datetime.now(timezone.utc).date()


def midnight(day):
    """date -> datetime at 00:00."""
    return datetime(day.year, day.month, day.day)


def fixed_window(bucket, today):
    """(start, end) for a fixed bucket; end is exclusive (start of tomorrow).

    7D/30D/1Y stop at the end of today, so future-dated rows are left out.
    All has no bounds.
    """
    if bucket == "All":
        return None, None
    if bucket == "1Y":
        # current month plus the 11 months before it
        year, month = today.year, today.month - 11
        if month < 1:
            year, month = year - 1, month + 12
        start = date(year, month, 1)
    elif bucket in ("7D", "30D"):
        # today counts as one of the days, so 7D = today + the 6 days before
        start = today - timedelta(days=6 if bucket == "7D" else 29)
    else:
        raise ValueError(f"Unknown bucket: {bucket}")
    return midnight(start), midnight(today + timedelta(days=1))


def custom_window(date_pair):
    """End date is inclusive, so go up to midnight of the next day."""
    start, end = date_pair
    return midnight(start), midnight(end + timedelta(days=1))


def resolve_windows(date_pair, today):
    """{bucket: (start, end)} for this request: the fixed buckets, or only Custom."""
    if date_pair is None:
        return {bucket: fixed_window(bucket, today) for bucket in FIXED_BUCKETS}
    return {CUSTOM_BUCKET: custom_window(date_pair)}


def select_window(orgs, start, end):
    """Rows created in [start, end). None bounds mean no limit."""
    if start is None and end is None:
        return orgs
    return orgs[(orgs["created_at"] >= start) & (orgs["created_at"] < end)]


# --------------------------------------------------------------------------- #
# Data loading and cleaning
# --------------------------------------------------------------------------- #
def read_mock_csv(filename, required):
    """Read a CSV from the mock_data folder as plain text and check its columns."""
    path = os.path.join(MOCK_DATA_DIR, filename)
    if not os.path.exists(path):
        raise DataSourceError(f"{filename} not found in mock_data folder")
    try:
        df = pd.read_csv(path, dtype=str)
    except pd.errors.EmptyDataError:
        df = pd.DataFrame()
    missing = [col for col in required if col not in df.columns]
    if missing:
        raise DataSourceError(f"{filename} is missing column(s): {', '.join(missing)}")
    return df


def parse_created_at(series):
    """Timestamps with or without a UTC offset -> naive UTC. Unreadable values -> NaT."""
    parsed = pd.to_datetime(series, errors="coerce", utc=True, format="ISO8601")
    return parsed.dt.tz_localize(None)


def to_bool(series):
    """Only true/t/1/yes (any case) count as True; 'False', blanks etc. are False."""
    return series.fillna("").astype(str).str.strip().str.lower().isin(TRUE_VALUES)


def to_rating(series):
    """Numeric ratings; missing, non-numeric and infinite values become NaN."""
    ratings = pd.to_numeric(series, errors="coerce")
    return ratings.where(~ratings.isin([math.inf, -math.inf]))


def load_organizations():
    """organizations.csv with clean types; rows without a readable created_at dropped."""
    orgs = read_mock_csv("organizations.csv", ORG_COLUMNS)
    orgs["created_at"] = parse_created_at(orgs["created_at"])
    orgs = orgs[orgs["created_at"].notna()].copy()
    orgs["is_collaborator"] = to_bool(orgs["is_collaborator"])
    orgs["is_contributor"] = to_bool(orgs["is_contributor"])
    orgs["org_rating"] = to_rating(orgs["org_rating"])
    orgs["org_type"] = orgs["org_type"].fillna("").map(normalize_org_type)
    return orgs


def load_country_state_ids(country):
    """state_ids for a country name or code. Raises BadRequestError if unknown."""
    countries = read_mock_csv("countries.csv", ("country_id", "country_code", "country_name"))
    match = (
        (countries["country_code"].fillna("").map(normalize_country) == country)
        | (countries["country_name"].fillna("").map(normalize_country) == country)
    )
    if not match.any():
        raise BadRequestError("Unknown country")
    states = read_mock_csv("states.csv", ("state_id", "country_id"))
    return states.loc[states["country_id"].isin(countries.loc[match, "country_id"]), "state_id"]


# --------------------------------------------------------------------------- #
# Filters
# --------------------------------------------------------------------------- #
def apply_filters(orgs, state_ids, org_type):
    """Apply the country (as state_ids) and organization_type filters once."""
    if state_ids is not None:
        orgs = orgs[orgs["state_id"].isin(state_ids)]
    if org_type is not None:
        orgs = orgs[orgs["org_type"] == org_type]
    return orgs


# --------------------------------------------------------------------------- #
# KPI calculations
# --------------------------------------------------------------------------- #
def total_organizations(orgs):
    """Number of organizations in the window."""
    return int(len(orgs))


def total_collaborators(orgs):
    """Organizations flagged as collaborators."""
    return int(orgs["is_collaborator"].sum())


def total_contributors(orgs):
    """Organizations flagged as contributors (independent of the collaborator flag)."""
    return int(orgs["is_contributor"].sum())


def avg_org_rating(orgs):
    """Mean of the valid ratings, rounded to 1 decimal; None if nothing is rated."""
    ratings = orgs["org_rating"].dropna()
    if ratings.empty:
        return None
    return round(float(ratings.mean()), 1)


# Response key -> calculation, in output order. Add new KPIs here.
KPI_CALCULATIONS = (
    ("total_organizations", total_organizations),
    ("total_collaborators", total_collaborators),
    ("total_contributors", total_contributors),
    ("avg_org_rating", avg_org_rating),
)


def compute_kpis(orgs):
    """Every KPI for one window's organizations."""
    return {name: calculate(orgs) for name, calculate in KPI_CALCULATIONS}


# --------------------------------------------------------------------------- #
# Response and handler
# --------------------------------------------------------------------------- #
def build_body(orgs, windows):
    """{bucket: KPIs} for already-filtered organizations."""
    return {bucket: compute_kpis(select_window(orgs, start, end))
            for bucket, (start, end) in windows.items()}


def build_response(status_code, body):
    """Same response format as the other analytics lambdas."""
    return {"statusCode": status_code, "headers": HEADERS, "body": json.dumps(body)}


def lambda_handler(event, context):
    """Lambda entry point."""
    try:
        body = parse_event_body(event)
        country, org_type = parse_filters(body)
        date_pair = parse_date_pair(body)
        state_ids = load_country_state_ids(country) if country else None
        orgs = apply_filters(load_organizations(), state_ids, org_type)
        windows = resolve_windows(date_pair, utc_today())
        return build_response(200, build_body(orgs, windows))
    except BadRequestError as exc:
        return build_response(400, {"error": str(exc)})
    except DataSourceError as exc:
        logger.error("Organization KPI analytics data source error: %s", exc)
        return build_response(500, {"error": INTERNAL_ERROR})
    except Exception:
        logger.exception("Organization KPI analytics failed")
        return build_response(500, {"error": INTERNAL_ERROR})
