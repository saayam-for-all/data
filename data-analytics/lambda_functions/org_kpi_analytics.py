"""Organization Dashboard KPIs API (#708).

Returns the four KPI cards at the top of the Organization Dashboard:
total_organizations, total_collaborators, total_contributors and avg_org_rating.

With no dates the response has 7D/30D/1Y/All and no Custom key.
If start_date and end_date are sent (YYYY-MM-DD, both inclusive), only Custom
is returned. The country and organization_type filters apply to all four KPIs
in every key.

Data comes from organizations.csv, states.csv and countries.csv in the
mock_data folder next to this file. No environment variables are needed.

Layout, so the KPIs can grow:
  - time_windows() works out every window in one place.
  - apply_filters() runs once, before any KPI is calculated.
  - each KPI is its own function, registered in KPIS. Adding a KPI means
    adding one function and one entry there.
"""

import json
import logging
import os
import re
from datetime import date, datetime, timedelta, timezone

import pandas as pd

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

FIXED_KEYS = ("7D", "30D", "1Y", "All")
CUSTOM_KEY = "Custom"
ORGANIZATION_TYPES = ("non_profit", "for_profit")
TRUE_VALUES = ("true", "t", "1", "yes")
VALID_RATINGS = (1, 5)  # same 1-5 range the Rating chart counts
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MOCK_DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mock_data")

DATE_ERROR = "Invalid date format or start_date after end_date"
ORG_TYPE_ERROR = "organization_type must be non_profit, for_profit or ALL"

HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,Authorization",
    "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
}


class BadRequestError(ValueError):
    """Bad input in the request (400)."""


# --- Request parsing -------------------------------------------------------


def parse_event_body(event):
    """Get the request dict out of the Lambda event.

    The body may be a JSON string (API Gateway) or an object (direct invoke).
    An empty body behaves like {}.
    """
    if not event:
        return {}
    body = event.get("body", event) if isinstance(event, dict) else event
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


def is_blank(value):
    """null or an empty/whitespace string counts as not supplied."""
    return value is None or (isinstance(value, str) and not value.strip())


def parse_date(value):
    """Strict YYYY-MM-DD only, e.g. 2026-1-1 and 01/01/2026 are rejected."""
    if not isinstance(value, str) or not DATE_PATTERN.match(value.strip()):
        raise BadRequestError(DATE_ERROR)
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:  # e.g. 2026-02-30
        raise BadRequestError(DATE_ERROR) from None


def parse_date_pair(body):
    """Returns (start, end), or None if neither date was sent."""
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


def normalize_country(value):
    """Uppercase and treat '_' like a space, so 'united_states' == 'United States'."""
    return " ".join(str(value).replace("_", " ").split()).upper()


def normalize_org_type(value):
    """Lowercase and treat '-' and spaces like '_', so 'Non-Profit' == 'non_profit'."""
    return "_".join(str(value).strip().lower().replace("-", " ").replace("_", " ").split())


def parse_country(body):
    """Returns the normalized country, or None for no filter."""
    country = body.get("country")
    if country is None:
        return None
    if not isinstance(country, str):
        raise BadRequestError("country must be a string")
    country = normalize_country(country)
    return None if country in ("", "ALL") else country


def parse_org_type(body):
    """Returns non_profit / for_profit, or None for no filter."""
    org_type = body.get("organization_type")
    if org_type is None:
        return None
    if not isinstance(org_type, str):
        raise BadRequestError("organization_type must be a string")
    org_type = normalize_org_type(org_type)
    if org_type in ("", "all"):
        return None
    if org_type not in ORGANIZATION_TYPES:
        raise BadRequestError(ORG_TYPE_ERROR)
    return org_type


# --- Time windows (one place, reused by every KPI) -------------------------


def utc_today():
    """created_at is stored in UTC, so the windows use the UTC date."""
    return datetime.now(timezone.utc).date()


def midnight(day):
    """date -> naive datetime at 00:00."""
    return datetime(day.year, day.month, day.day)


def fixed_window(key, today):
    """(start, end) for a fixed key. End is exclusive (midnight after today).

    None, None means no bounds (All).
    """
    if key == "All":
        return None, None
    if key == "1Y":
        # the current month and the 11 months before it, from the 1st
        year, month = today.year, today.month - 11
        if month < 1:
            year, month = year - 1, month + 12
        start = date(year, month, 1)
    else:
        # today counts as one of the days: 7D = today + the 6 days before
        start = today - timedelta(days=6 if key == "7D" else 29)
    return midnight(start), midnight(today + timedelta(days=1))


def custom_window(date_pair):
    """Both dates inclusive, so the end is midnight after end_date."""
    start, end = date_pair
    return midnight(start), midnight(end + timedelta(days=1))


def time_windows(date_pair, today):
    """{key: (start, end_exclusive)} for the keys this request returns."""
    if date_pair is None:
        return {key: fixed_window(key, today) for key in FIXED_KEYS}
    return {CUSTOM_KEY: custom_window(date_pair)}


def in_window(orgs, start, end):
    """Organizations created in [start, end). No bounds means everything."""
    if start is None:
        return orgs
    created = orgs["created_at"]
    return orgs[(created >= start) & (created < end)]


# --- Data loading -----------------------------------------------------------


def read_mock_csv(filename):
    """Read a CSV from the mock_data folder next to this file, as text."""
    return pd.read_csv(os.path.join(MOCK_DATA_DIR, filename), dtype=str)


def to_bool(series):
    """Anything other than true/t/1/yes counts as False."""
    return series.fillna("").str.strip().str.lower().isin(TRUE_VALUES)


def load_organizations():
    """organizations.csv with created_at, flags and rating cleaned up."""
    orgs = read_mock_csv("organizations.csv")

    # "2025-08-17 12:41:00" and "2025-08-17T12:41:00+00:00" give the same
    # naive UTC timestamp. Rows whose created_at can't be read are dropped.
    orgs["created_at"] = pd.to_datetime(
        orgs["created_at"], utc=True, errors="coerce", format="ISO8601"
    ).dt.tz_localize(None)
    orgs = orgs[orgs["created_at"].notna()].copy()

    orgs["is_collaborator"] = to_bool(orgs["is_collaborator"])
    # is_contributor isn't in every dataset yet, count it as False if missing
    if "is_contributor" in orgs.columns:
        orgs["is_contributor"] = to_bool(orgs["is_contributor"])
    else:
        orgs["is_contributor"] = False
    orgs["org_rating"] = pd.to_numeric(orgs["org_rating"], errors="coerce")
    return orgs


# --- Filters (applied once, before any KPI) ---------------------------------


def resolve_country(country, countries):
    """country_id for a code (USA) or a name (United States)."""
    codes = countries["country_code"].fillna("").map(normalize_country)
    names = countries["country_name"].fillna("").map(normalize_country)
    match = countries.loc[(codes == country) | (names == country), "country_id"]
    if match.empty:
        raise BadRequestError("Unknown country")
    return match.iloc[0]


def apply_filters(orgs, states, country_id, org_type):
    """Narrow organizations by country (org -> state -> country) and type."""
    if country_id is not None:
        state_ids = states.loc[states["country_id"] == country_id, "state_id"]
        orgs = orgs[orgs["state_id"].isin(state_ids)]
    if org_type is not None:
        orgs = orgs[orgs["org_type"].fillna("").map(normalize_org_type) == org_type]
    return orgs


# --- KPIs (one function each) -----------------------------------------------


def total_organizations(orgs):
    """Number of organizations created in the window."""
    return int(len(orgs))


def total_collaborators(orgs):
    """Number of those organizations flagged as collaborators."""
    return int(orgs["is_collaborator"].sum())


def total_contributors(orgs):
    """Number of those organizations flagged as contributors."""
    return int(orgs["is_contributor"].sum())


def avg_org_rating(orgs):
    """Average rating, 1 decimal. Unrated organizations are ignored.

    None when no organization in the window has a rating.
    """
    low, high = VALID_RATINGS
    ratings = orgs["org_rating"]
    ratings = ratings[ratings.between(low, high)]
    if ratings.empty:
        return None
    return round(float(ratings.mean()), 1)


# Response order follows this dict.
KPIS = {
    "total_organizations": total_organizations,
    "total_collaborators": total_collaborators,
    "total_contributors": total_contributors,
    "avg_org_rating": avg_org_rating,
}


def compute_kpis(orgs):
    """Every KPI for one set of organizations."""
    return {name: kpi(orgs) for name, kpi in KPIS.items()}


def build_body(orgs, windows):
    """{key: kpis} for each window."""
    return {key: compute_kpis(in_window(orgs, start, end)) for key, (start, end) in windows.items()}


# --- Handler ----------------------------------------------------------------


def build_response(status_code, body):
    """Same response format as the other analytics lambdas."""
    return {"statusCode": status_code, "headers": HEADERS, "body": json.dumps(body)}


def lambda_handler(event, context):
    """Lambda entry point."""
    try:
        body = parse_event_body(event)
        date_pair = parse_date_pair(body)
        country = parse_country(body)
        org_type = parse_org_type(body)

        orgs = load_organizations()
        states = read_mock_csv("states.csv")
        countries = read_mock_csv("countries.csv")
        country_id = resolve_country(country, countries) if country else None

        orgs = apply_filters(orgs, states, country_id, org_type)
        windows = time_windows(date_pair, utc_today())
        return build_response(200, build_body(orgs, windows))
    except BadRequestError as exc:
        return build_response(400, {"error": str(exc)})
    except Exception:
        logger.exception("Organization KPI analytics failed")
        return build_response(500, {"error": "Internal server error"})
