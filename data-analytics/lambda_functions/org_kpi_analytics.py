"""Organization KPI analytics for the Organization dashboard (#708).

Returns four KPIs per time window: total_organizations, total_collaborators,
total_contributors and avg_org_rating.
With no dates the response has 7D/30D/1Y/All and no Custom key.
If start_date and end_date are sent (YYYY-MM-DD, both inclusive), only Custom
is returned.
The country and organization_type filters apply to all four KPIs in every case.

Windows are date based and use the current UTC date as "today":
    7D  - today and the 6 days before it.
    30D - today and the 29 days before it.
    1Y  - the 1st of the month 11 months before the current month, to today.
    All - no start or end limit.

Data comes from organizations.csv, states.csv and countries.csv in the
mock_data folder next to this file. No environment variables are needed.
"""

import csv
import json
import os
import re
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

MOCK_DATA_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "mock_data"
)
ORGANIZATIONS_FILE = "organizations.csv"
STATES_FILE = "states.csv"
COUNTRIES_FILE = "countries.csv"

FIXED_WINDOWS = ("7D", "30D", "1Y", "All")
WINDOW_DAYS = {"7D": 7, "30D": 30}
YEAR_WINDOW_MONTHS = 12
CUSTOM_WINDOW = "Custom"
ALL_VALUE = "all"
DATE_FORMAT = "%Y-%m-%d"
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TRUE_VALUES = ("true", "t", "1", "yes")
ORG_TYPES = ("non_profit", "for_profit")

ERROR_INVALID_DATE = "Invalid date format or start_date after end_date"
ERROR_COUNTRY_TYPE = "country must be a string"
ERROR_UNKNOWN_COUNTRY = "Unknown country"
ERROR_ORG_TYPE_TYPE = "organization_type must be a string"
ERROR_ORG_TYPE_VALUE = (
    "organization_type must be non_profit, for_profit or ALL"
)
ERROR_INVALID_BODY = "Request body must be a valid JSON object"
ERROR_INTERNAL = "Internal server error"

HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,Authorization",
    "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
}


class BadRequestError(ValueError):
    """Raised when the request is invalid and a 400 should be returned."""


def get_window_bounds(
    window: str,
    today: date,
    custom_start: Optional[date] = None,
    custom_end: Optional[date] = None,
) -> tuple[Optional[date], Optional[date]]:
    """Return the inclusive (start, end) dates for a window.

    Every KPI uses the bounds from this function.

    Args:
        window: One of "7D", "30D", "1Y", "All" or "Custom".
        today: The current UTC date.
        custom_start: Start date for the Custom window.
        custom_end: End date for the Custom window.

    Returns:
        (start, end) as dates, both inclusive. None means no limit.

    Raises:
        ValueError: If the window name is unknown.
    """
    if window == "All":
        return None, None
    if window == CUSTOM_WINDOW:
        return custom_start, custom_end
    if window in WINDOW_DAYS:
        return today - timedelta(days=WINDOW_DAYS[window] - 1), today
    if window == "1Y":
        month_index = today.year * 12 + (today.month - 1)
        month_index -= YEAR_WINDOW_MONTHS - 1
        start = date(month_index // 12, month_index % 12 + 1, 1)
        return start, today
    raise ValueError(f"Unknown window: {window}")


def parse_created_at(value: Optional[str]) -> Optional[datetime]:
    """Parse a created_at value into a naive UTC datetime.

    Accepts "YYYY-MM-DD HH:MM:SS" and ISO 8601 strings, with or without a
    timezone offset. Offset-aware values are converted to UTC and the tzinfo
    is dropped, so both forms compare the same way.

    Args:
        value: The raw created_at string.

    Returns:
        The parsed datetime, or None if the value is blank or unparseable.
    """
    if not value or not value.strip():
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


def parse_bool(value: Optional[str]) -> bool:
    """Return True if a CSV flag such as "True" means true."""
    return str(value or "").strip().lower() in TRUE_VALUES


def parse_rating(value: Optional[str]) -> Optional[float]:
    """Return the org rating as a float, or None when blank or invalid."""
    if value is None or not str(value).strip():
        return None
    try:
        return float(value)
    except ValueError:
        return None


def normalize_country(value: Optional[str]) -> str:
    """Normalize a country name or code for comparison.

    Lowercases and treats spaces and underscores the same, so
    "United States", "united_states" and "UNITED_STATES" are equal.
    """
    text = (value or "").replace("_", " ").lower()
    return " ".join(text.split())


def normalize_org_type(value: Optional[str]) -> str:
    """Normalize an organization type such as "Non-Profit" to "non_profit"."""
    text = re.sub(r"[\s\-_]+", "_", (value or "").strip().lower())
    return text.strip("_")


def read_csv(file_name: str) -> list[dict[str, str]]:
    """Read a CSV file from the mock_data folder into a list of dicts."""
    path = os.path.join(MOCK_DATA_DIR, file_name)
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def load_countries() -> list[dict[str, str]]:
    """Return every country with its country_name and country_code."""
    return [
        {
            "country_name": (row.get("country_name") or "").strip(),
            "country_code": (row.get("country_code") or "").strip(),
        }
        for row in read_csv(COUNTRIES_FILE)
    ]


def load_rows() -> list[dict[str, Any]]:
    """Load the three CSVs and join them into one row per organization.

    Joins organizations.state_id -> states.state_id and
    states.country_id -> countries.country_id. Rows whose created_at cannot
    be parsed are skipped.

    Returns:
        A list of dicts with country_name, country_code, org_type,
        is_collaborator, is_contributor, org_rating and created_at (a naive
        UTC datetime).
    """
    countries = {
        row["country_id"]: (
            (row.get("country_name") or "").strip(),
            (row.get("country_code") or "").strip(),
        )
        for row in read_csv(COUNTRIES_FILE)
    }
    state_to_country = {
        row["state_id"]: countries.get(row["country_id"], ("", ""))
        for row in read_csv(STATES_FILE)
    }

    rows = []
    for org in read_csv(ORGANIZATIONS_FILE):
        created_at = parse_created_at(org.get("created_at"))
        if created_at is None:
            continue
        country_name, country_code = state_to_country.get(
            org.get("state_id"), ("", "")
        )
        rows.append({
            "country_name": country_name,
            "country_code": country_code,
            "org_type": normalize_org_type(org.get("org_type")),
            "is_collaborator": parse_bool(org.get("is_collaborator")),
            "is_contributor": parse_bool(org.get("is_contributor")),
            "org_rating": parse_rating(org.get("org_rating")),
            "created_at": created_at,
        })
    return rows


def apply_filters(
    rows: list[dict[str, Any]],
    country: Optional[str],
    organization_type: Optional[str],
) -> list[dict[str, Any]]:
    """Keep rows that match the country and organization_type filters.

    Runs exactly once per request, before any window or KPI is applied.

    Args:
        rows: Joined rows from load_rows().
        country: Validated country_name (e.g. UNITED_STATES), or None.
        organization_type: non_profit or for_profit, or None.

    Returns:
        The rows that pass both filters.
    """
    country_key = normalize_country(country) if country else None

    filtered = []
    for row in rows:
        if country_key and normalize_country(row["country_name"]) != (
            country_key
        ):
            continue
        if organization_type and row["org_type"] != organization_type:
            continue
        filtered.append(row)
    return filtered


def filter_by_window(
    rows: list[dict[str, Any]],
    start: Optional[date],
    end: Optional[date],
) -> list[dict[str, Any]]:
    """Keep already-filtered rows whose created_at falls inside the window.

    Called once per window. Rows are compared by the UTC date of created_at
    and both bounds are inclusive.

    Args:
        rows: Rows already filtered by apply_filters().
        start: Inclusive start date, or None for no limit.
        end: Inclusive end date, or None for no limit.

    Returns:
        The rows inside the window.
    """
    return [
        row
        for row in rows
        if (start is None or row["created_at"].date() >= start)
        and (end is None or row["created_at"].date() <= end)
    ]


def count_total_organizations(rows: list[dict[str, Any]]) -> int:
    """Return the number of organizations in the filtered rows."""
    return len(rows)


def count_total_collaborators(rows: list[dict[str, Any]]) -> int:
    """Return the number of organizations where is_collaborator is True."""
    return sum(1 for row in rows if row["is_collaborator"])


def count_total_contributors(rows: list[dict[str, Any]]) -> int:
    """Return the number of organizations where is_contributor is True."""
    return sum(1 for row in rows if row["is_contributor"])


def calc_avg_org_rating(rows: list[dict[str, Any]]) -> Optional[float]:
    """Return the mean rating of rated organizations, rounded to 1 decimal.

    Unrated organizations are ignored. Returns None if no row has a rating.
    """
    ratings = [
        row["org_rating"] for row in rows if row["org_rating"] is not None
    ]
    if not ratings:
        return None
    return round(sum(ratings) / len(ratings), 1)


def build_window_result(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Calculate the four KPIs for one window's already-filtered rows."""
    return {
        "total_organizations": count_total_organizations(rows),
        "total_collaborators": count_total_collaborators(rows),
        "total_contributors": count_total_contributors(rows),
        "avg_org_rating": calc_avg_org_rating(rows),
    }


def parse_event_body(event: Any) -> dict[str, Any]:
    """Return the request parameters from a Lambda event.

    Uses event["body"] if present, otherwise the event itself. The body may
    be a JSON string or a dict; empty or missing acts like {}.

    Raises:
        BadRequestError: If the body is not valid JSON or not an object.
    """
    if event is None:
        return {}
    body = event.get("body", event) if isinstance(event, dict) else event
    if isinstance(body, bytes):
        try:
            body = body.decode("utf-8")
        except UnicodeDecodeError:
            raise BadRequestError(ERROR_INVALID_BODY) from None
    if body is None or (isinstance(body, str) and not body.strip()):
        return {}
    if isinstance(body, str):
        try:
            body = json.loads(body)
        except json.JSONDecodeError:
            raise BadRequestError(ERROR_INVALID_BODY) from None
    if not isinstance(body, dict):
        raise BadRequestError(ERROR_INVALID_BODY)
    return body


def is_blank(value: Any) -> bool:
    """Return True if a request value is missing, null or a blank string."""
    return value is None or (isinstance(value, str) and not value.strip())


def parse_date(value: Any) -> Optional[date]:
    """Parse a YYYY-MM-DD request date, or return None if it is blank.

    Raises:
        BadRequestError: If the value is present but not a valid
            YYYY-MM-DD date.
    """
    if is_blank(value):
        return None
    if not isinstance(value, str) or not DATE_PATTERN.match(value.strip()):
        raise BadRequestError(ERROR_INVALID_DATE)
    try:
        return datetime.strptime(value.strip(), DATE_FORMAT).date()
    except ValueError:
        raise BadRequestError(ERROR_INVALID_DATE) from None


def parse_date_range(
    params: dict[str, Any],
) -> tuple[Optional[date], Optional[date]]:
    """Return the custom (start_date, end_date), or (None, None) if absent.

    Raises:
        BadRequestError: If only one date is supplied, a date is badly
            formatted, or start_date is after end_date.
    """
    start_date = parse_date(params.get("start_date"))
    end_date = parse_date(params.get("end_date"))
    if (start_date is None) != (end_date is None):
        raise BadRequestError(ERROR_INVALID_DATE)
    if start_date and end_date and start_date > end_date:
        raise BadRequestError(ERROR_INVALID_DATE)
    return start_date, end_date


def resolve_country(
    value: Any, countries: list[dict[str, str]]
) -> Optional[str]:
    """Validate the country filter and return its country_name.

    Accepts a country code (USA) or name (United States), case-insensitive,
    with spaces and underscores treated the same. Blank, null or "ALL"
    means no filter.

    Raises:
        BadRequestError: If the value is not a string or not a known country.
    """
    if value is None:
        return None
    if not isinstance(value, str):
        raise BadRequestError(ERROR_COUNTRY_TYPE)
    key = normalize_country(value)
    if not key or key == ALL_VALUE:
        return None
    for country in countries:
        if key in (
            normalize_country(country["country_name"]),
            normalize_country(country["country_code"]),
        ):
            return country["country_name"]
    raise BadRequestError(ERROR_UNKNOWN_COUNTRY)


def resolve_org_type(value: Any) -> Optional[str]:
    """Validate the organization_type filter and return its normal form.

    Accepts non_profit, for_profit or ALL in any case, with hyphens, spaces
    and underscores treated the same. Blank, null or "ALL" means no filter.

    Raises:
        BadRequestError: If the value is not a string or not an allowed type.
    """
    if value is None:
        return None
    if not isinstance(value, str):
        raise BadRequestError(ERROR_ORG_TYPE_TYPE)
    key = normalize_org_type(value)
    if not key or key == ALL_VALUE:
        return None
    if key not in ORG_TYPES:
        raise BadRequestError(ERROR_ORG_TYPE_VALUE)
    return key


def build_response(status_code: int, body: dict[str, Any]) -> dict[str, Any]:
    """Wrap a body dict in an API Gateway proxy response."""
    return {
        "statusCode": status_code,
        "headers": dict(HEADERS),
        "body": json.dumps(body),
    }


def lambda_handler(event: Any, context: Any) -> dict[str, Any]:
    """Handle a KPI request and return the four KPIs per window.

    Args:
        event: API Gateway event or a plain dict of parameters.
        context: Lambda context (unused).

    Returns:
        An API Gateway proxy response: 200 with the KPIs, 400 for bad input
        or 500 for unexpected failures. Errors have an "error" key.
    """
    try:
        params = parse_event_body(event)
        start_date, end_date = parse_date_range(params)
        country = resolve_country(params.get("country"), load_countries())
        organization_type = resolve_org_type(params.get("organization_type"))

        rows = apply_filters(load_rows(), country, organization_type)
        today = datetime.now(timezone.utc).date()
        windows = (CUSTOM_WINDOW,) if start_date else FIXED_WINDOWS

        result = {}
        for window in windows:
            start, end = get_window_bounds(
                window, today, start_date, end_date
            )
            window_rows = filter_by_window(rows, start, end)
            result[window] = build_window_result(window_rows)
        return build_response(200, result)
    except BadRequestError as error:
        return build_response(400, {"error": str(error)})
    except Exception:  # pylint: disable=broad-except
        return build_response(500, {"error": ERROR_INTERNAL})


if __name__ == "__main__":
    print(json.dumps(json.loads(lambda_handler({}, None)["body"]), indent=2))
