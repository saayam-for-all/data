"""KPI cards for the Organization Dashboard (#708).

Returns total_organizations, total_collaborators, total_contributors and
avg_org_rating for each time window.

With no dates the response has 7D/30D/1Y/All. With start_date and end_date
(YYYY-MM-DD, both inclusive) it has only Custom. The country and
organization_type filters apply to every KPI in every window.

Data comes from organizations.csv, states.csv and countries.csv in the
mock_data folder next to this file. No environment variables are needed.
"""

import json
import logging
import os
import re
from datetime import date, datetime, timedelta, timezone

import pandas as pd

logger = logging.getLogger(__name__)

MOCK_DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mock_data")
ORGANIZATION_TYPES = ("non_profit", "for_profit")
TRUE_VALUES = ("true", "t", "1", "yes")
DATE_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
DATE_ERROR = "Invalid date format or start_date after end_date"

HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,Authorization",
    "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
}


class BadRequestError(ValueError):
    """Invalid input in the request (400)."""


# --------------------------------------------------------------------------- #
# Request parsing
# --------------------------------------------------------------------------- #
def is_blank(value):
    """null and empty strings count as not supplied."""
    return value is None or (isinstance(value, str) and not value.strip())


def parse_body(event):
    """Return the request as a dict, from API Gateway or a direct invocation."""
    if event is None:
        return {}
    body = event.get("body", event) if isinstance(event, dict) else event
    if is_blank(body):
        return {}
    if isinstance(body, str):
        try:
            body = json.loads(body)
        except json.JSONDecodeError:
            raise BadRequestError("Request body is not valid JSON") from None
    if not isinstance(body, dict):
        raise BadRequestError("Request body must be a JSON object")
    return body


def parse_date(value):
    """Strict YYYY-MM-DD."""
    if not isinstance(value, str) or not DATE_PATTERN.fullmatch(value.strip()):
        raise BadRequestError(DATE_ERROR)
    try:
        return date.fromisoformat(value.strip())
    except ValueError:  # e.g. 2026-02-30
        raise BadRequestError(DATE_ERROR) from None


def parse_date_pair(body):
    """Return (start, end), or None when neither date was supplied."""
    start, end = body.get("start_date"), body.get("end_date")
    if is_blank(start) and is_blank(end):
        return None
    start, end = parse_date(start), parse_date(end)  # a missing half fails here
    if start > end:
        raise BadRequestError(DATE_ERROR)
    return start, end


def normalize_country(value):
    """'united_states' and 'United States' both become 'UNITED STATES'."""
    return " ".join(value.replace("_", " ").split()).upper()


def parse_country(body):
    """Return the normalized country, or None for no filter."""
    value = body.get("country")
    if is_blank(value):
        return None
    if not isinstance(value, str):
        raise BadRequestError("country must be a string")
    country = normalize_country(value)
    return None if country == "ALL" else country


def normalize_org_type(value):
    """'Non-Profit', 'non profit' and 'nonprofit' all become 'non_profit'."""
    org_type = re.sub(r"[\s_-]+", "_", value.strip().lower())
    return {"nonprofit": "non_profit", "forprofit": "for_profit"}.get(org_type, org_type)


def parse_org_type(body):
    """Return non_profit or for_profit, or None for no filter."""
    value = body.get("organization_type")
    if is_blank(value):
        return None
    if not isinstance(value, str):
        raise BadRequestError("organization_type must be a string")
    org_type = normalize_org_type(value)
    if org_type == "all":
        return None
    if org_type not in ORGANIZATION_TYPES:
        raise BadRequestError("organization_type must be non_profit, for_profit or ALL")
    return org_type


# --------------------------------------------------------------------------- #
# Data loading
# --------------------------------------------------------------------------- #
def read_csv(filename):
    # keep_default_na=False so an ID or code such as "NA" is not read as missing
    return pd.read_csv(os.path.join(MOCK_DATA_DIR, filename), dtype=str, keep_default_na=False)


def to_bool(series):
    return series.str.strip().str.lower().isin(TRUE_VALUES)


def load_organizations():
    """Organizations with typed columns; unreadable created_at rows are dropped."""
    orgs = read_csv("organizations.csv")
    # Offsets are converted to UTC; values without one are already UTC
    created_at = pd.to_datetime(orgs["created_at"], errors="coerce", utc=True, format="ISO8601")
    orgs = orgs[created_at.notna()].copy()
    orgs["created_date"] = created_at[created_at.notna()].dt.date
    orgs["is_collaborator"] = to_bool(orgs["is_collaborator"])
    orgs["is_contributor"] = to_bool(orgs["is_contributor"])
    orgs["org_rating"] = pd.to_numeric(orgs["org_rating"], errors="coerce")
    return orgs


# --------------------------------------------------------------------------- #
# Filters (applied once, before any KPI)
# --------------------------------------------------------------------------- #
def filter_by_country(orgs, country):
    """Keep organizations in the country (matched on code or name) via their state."""
    countries = read_csv("countries.csv")
    matches = (countries["country_code"].map(normalize_country) == country) | (
        countries["country_name"].map(normalize_country) == country
    )
    if not matches.any():
        raise BadRequestError("Unknown country")
    states = read_csv("states.csv")
    in_country = states["country_id"].isin(countries.loc[matches, "country_id"])
    return orgs[orgs["state_id"].isin(states.loc[in_country, "state_id"])]


def filter_by_org_type(orgs, org_type):
    return orgs[orgs["org_type"].map(normalize_org_type) == org_type]


def apply_filters(orgs, country, org_type):
    if country:
        orgs = filter_by_country(orgs, country)
    if org_type:
        orgs = filter_by_org_type(orgs, org_type)
    return orgs


# --------------------------------------------------------------------------- #
# Time windows: (first day, last day), both inclusive; None means unbounded
# --------------------------------------------------------------------------- #
def fixed_windows(today):
    months = today.year * 12 + today.month - 1 - 11  # 11 months before this one
    return {
        "7D": (today - timedelta(days=6), today),
        "30D": (today - timedelta(days=29), today),
        "1Y": (date(months // 12, months % 12 + 1, 1), today),
        "All": (None, None),
    }


def get_windows(date_pair, today):
    return {"Custom": date_pair} if date_pair else fixed_windows(today)


def in_window(orgs, start, end):
    if start is not None:
        orgs = orgs[orgs["created_date"] >= start]
    if end is not None:
        orgs = orgs[orgs["created_date"] <= end]
    return orgs


# --------------------------------------------------------------------------- #
# KPIs: each takes the organizations of one window. Add new ones to KPIS.
# --------------------------------------------------------------------------- #
def total_organizations(orgs):
    return len(orgs)


def total_collaborators(orgs):
    return int(orgs["is_collaborator"].sum())


def total_contributors(orgs):
    return int(orgs["is_contributor"].sum())


def avg_org_rating(orgs):
    """Mean of the rated organizations to 1 decimal, or None if none are rated."""
    ratings = orgs["org_rating"].dropna()
    return None if ratings.empty else round(float(ratings.mean()), 1)


KPIS = {
    "total_organizations": total_organizations,
    "total_collaborators": total_collaborators,
    "total_contributors": total_contributors,
    "avg_org_rating": avg_org_rating,
}


def calculate_kpis(orgs):
    return {name: calculate(orgs) for name, calculate in KPIS.items()}


# --------------------------------------------------------------------------- #
# Handler
# --------------------------------------------------------------------------- #
def build_response(status_code, body):
    return {"statusCode": status_code, "headers": HEADERS, "body": json.dumps(body)}


def lambda_handler(event, context):
    try:
        body = parse_body(event)
        date_pair = parse_date_pair(body)
        country = parse_country(body)
        org_type = parse_org_type(body)

        orgs = apply_filters(load_organizations(), country, org_type)
        windows = get_windows(date_pair, datetime.now(timezone.utc).date())

        return build_response(
            200,
            {key: calculate_kpis(in_window(orgs, *window)) for key, window in windows.items()},
        )
    except BadRequestError as exc:
        return build_response(400, {"error": str(exc)})
    except Exception:
        logger.exception("Organization KPI analytics failed")
        return build_response(500, {"error": "Internal server error"})
