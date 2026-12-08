"""Organization Dashboard KPI API (#708).

Returns the four KPI cards at the top of the Organization Dashboard:
total_organizations, total_collaborators, total_contributors and avg_org_rating.

With no dates the response has 7D/30D/1Y/All and no Custom key. If start_date
and end_date are sent (YYYY-MM-DD, both inclusive), only Custom is returned.
The country and organization_type filters apply to all four KPIs in every key.

Data comes from organizations.csv, states.csv and countries.csv in a mock_data
folder next to this file, as in the Lambda zip layout. No environment variables.
That folder is not committed: copy the three CSVs from
data-analytics/mock-data-generation/ to run this locally.

The KPIs are meant to grow (see the issue's Future scope), so three things are
kept apart deliberately:

  * resolve_windows() is the only place that knows what "7D" means, and every
    KPI reads its rows from it.
  * each KPI is its own named function, registered in KPI_CALCULATORS, so
    adding one is a single entry and no existing calculation changes.
  * apply_filters() runs once over the whole frame, before any KPI is
    calculated.
"""

import json
import logging
import os
import re
from datetime import date, datetime, timedelta, timezone

import pandas as pd

logger = logging.getLogger(__name__)

MOCK_DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mock_data")

FIXED_KEYS = ("7D", "30D", "1Y", "All")
ORGANIZATION_TYPES = ("non_profit", "for_profit")
TRUE_VALUES = ("true", "t", "1", "yes")
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# One message covers a half pair, a bad format and start after end, because the
# issue specifies the same text for all three.
DATE_ERROR = "Invalid date format or start_date after end_date"

HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,Authorization",
    "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
}


class BadRequestError(ValueError):
    """Bad input in the request (400)."""


class DataSourceError(RuntimeError):
    """Missing file or column on our side (500)."""


# --------------------------------------------------------------- the request


def parse_event_body(event):
    """Get the filters dict out of the Lambda event.

    The body may arrive as a JSON string from API Gateway or as an object, and
    an empty body behaves like {}.
    """
    if not event:
        return {}
    body = event.get("body", event) if isinstance(event, dict) else event
    if body is None or body == "":
        return {}
    if isinstance(body, str):
        try:
            body = json.loads(body)
        except json.JSONDecodeError:
            raise BadRequestError("Invalid JSON in request body") from None
    if not isinstance(body, dict):
        raise BadRequestError("Request body must be a JSON object")
    return body


def is_blank(value):
    """Null or an empty/whitespace string counts as "not supplied"."""
    return value is None or (isinstance(value, str) and not value.strip())


def parse_date(value):
    """Parse a strict YYYY-MM-DD string into a date."""
    if not isinstance(value, str) or not DATE_PATTERN.match(value.strip()):
        # Rejects 01/01/2026 and 2026-1-1, which strptime alone would accept.
        raise BadRequestError(DATE_ERROR)
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        raise BadRequestError(DATE_ERROR) from None


def parse_date_pair(body):
    """Returns (start, end), or None when the pair wasn't sent."""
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
    """Uppercase and treat '_' and spaces alike: 'united states' -> 'UNITED_STATES'."""
    return "_".join(str(value).replace("_", " ").split()).upper()


def normalize_org_type(value):
    """Lowercase and treat '-' and spaces like '_', so 'Non-Profit' == 'non_profit'."""
    return "_".join(str(value).replace("-", " ").replace("_", " ").split()).lower()


def parse_country(body):
    """Validate the country filter's type and return a normalized needle.

    None means no filter. Only the type check happens here; matching the value
    against the data needs countries.csv and so happens in resolve_country_id.
    """
    value = body.get("country")
    if value is None:
        return None
    if not isinstance(value, str):
        raise BadRequestError("country must be a string")
    needle = normalize_country(value)
    if needle in ("", "ALL"):
        return None
    return needle


def parse_org_type(body):
    """Validate the organization_type filter. None means no filter."""
    value = body.get("organization_type")
    if value is None:
        return None
    if not isinstance(value, str):
        raise BadRequestError("organization_type must be a string")
    normalized = normalize_org_type(value)
    if normalized in ("", "all"):
        return None
    if normalized not in ORGANIZATION_TYPES:
        raise BadRequestError(
            "organization_type must be non_profit, for_profit or ALL"
        )
    return normalized


# ----------------------------------------------------------------- the data


def read_mock_csv(data_dir, *filenames):
    """Read the first of these CSVs found in the data folder, as plain text.

    dtype=str on purpose: it stops pandas guessing a type per column, which is
    what makes the boolean and rating handling below predictable. Read without
    it, is_collaborator comes back as bool dtype on this data and as object
    dtype on data with a blank, and the two need different code.
    """
    for filename in filenames:
        path = os.path.join(data_dir, filename)
        if os.path.exists(path):
            return pd.read_csv(path, dtype=str)
    raise DataSourceError(f"{filenames[0]} not found in mock_data folder")


def to_bool(series):
    """Anything other than true/t/1/yes counts as False.

    astype(str) first so this is correct whichever way the column was read:
    bool dtype gives "True", text gives "TRUE"/"true", numbers give "1", and a
    missing value gives "nan", which is not in TRUE_VALUES.
    """
    return series.astype(str).str.strip().str.lower().isin(TRUE_VALUES)


def to_timestamp(series):
    """Parse created_at, treating naive values as UTC.

    utc=True makes '2025-08-17T12:41:00+00:00' and '2025-08-17 12:41:00' the
    same instant, which the issue requires. tz_localize(None) then drops back
    to naive UTC so the comparisons against window dates stay simple.

    format="ISO8601" is not optional. Left to itself, pandas infers a format
    from the first value and then applies it strictly to the whole column, so a
    column holding both forms silently parses only the ones matching the first
    row and the rest become NaT - dropped below as unreadable. Measured on
    pandas 2.2.2: a two-row mixed column parsed 1 of 2. Naming the format
    parses each value on its own merit. It is also stricter than
    format="mixed", which would fall back to guessing non-ISO dates.
    """
    parsed = pd.to_datetime(series, utc=True, errors="coerce", format="ISO8601")
    return parsed.dt.tz_localize(None)


def load_organizations(data_dir=MOCK_DATA_DIR):
    """Load organizations, states and countries, typed and ready to filter."""
    orgs = read_mock_csv(data_dir, "organizations.csv")
    states = read_mock_csv(data_dir, "states.csv", "state.csv")
    countries = read_mock_csv(data_dir, "countries.csv", "country.csv")

    for column in ("org_id", "state_id", "org_type", "created_at"):
        if column not in orgs.columns:
            raise DataSourceError(f"organizations.csv is missing column: {column}")

    orgs = orgs.copy()
    orgs["created_at"] = to_timestamp(orgs["created_at"])
    # "Rows where created_at can't be read are ignored."
    orgs = orgs[orgs["created_at"].notna()]

    for column in ("is_collaborator", "is_contributor"):
        # Not in every dataset yet; count a missing column as all-False rather
        # than failing, so one absent flag does not take the whole API down.
        orgs[column] = (
            to_bool(orgs[column]) if column in orgs.columns else False
        )

    orgs["org_rating"] = (
        pd.to_numeric(orgs["org_rating"], errors="coerce")
        if "org_rating" in orgs.columns
        else pd.NA
    )
    orgs["org_type"] = orgs["org_type"].fillna("").map(normalize_org_type)

    return orgs, states, countries


def resolve_country_id(countries, needle):
    """Match a normalized country needle to its country_id.

    Accepts a code (USA) or a name (United States), case-insensitively, with
    spaces and underscores treated the same. None needle means no filter.
    """
    if needle is None:
        return None

    # "Unknown country" is a statement about the request, so it needs a usable
    # lookup table to be true. With no columns to match on, or no rows at all,
    # nothing could ever match and returning 400 would blame the caller for a
    # broken countries.csv. Those are 500s.
    if "country_id" not in countries.columns:
        raise DataSourceError("countries.csv is missing column: country_id")
    matchable = [
        column
        for column in ("country_code", "country_name")
        if column in countries.columns
    ]
    if not matchable:
        raise DataSourceError(
            "countries.csv has neither a country_code nor a country_name column"
        )
    if countries.empty:
        raise DataSourceError("countries.csv has no rows")

    candidates = pd.Series(False, index=countries.index)
    for column in matchable:
        candidates |= countries[column].fillna("").map(normalize_country) == needle
    matches = countries.loc[candidates, "country_id"]
    if matches.empty:
        raise BadRequestError("Unknown country")
    return matches.iloc[0]


# -------------------------------------------------------------- the filters


def apply_filters(orgs, states, country_id, org_type):
    """Apply both filters once, before any KPI is calculated.

    The country filter goes organization -> state -> country by looking up the
    country's state_ids and testing membership, rather than merging the three
    frames. These KPIs are counts, and a merge would emit an organization once
    per matching state row: a duplicated state_id in a regenerated CSV would
    inflate all four KPIs at once with nothing looking obviously wrong. isin
    cannot do that however the lookup tables change.
    """
    filtered = orgs
    if country_id is not None:
        state_ids = states.loc[
            states["country_id"].fillna("").map(str) == str(country_id), "state_id"
        ]
        filtered = filtered[filtered["state_id"].isin(set(state_ids))]
    if org_type is not None:
        filtered = filtered[filtered["org_type"] == org_type]
    return filtered


# -------------------------------------------------------------- the windows


def utc_today():
    """created_at is stored in UTC, so the windows use the UTC date."""
    return datetime.now(timezone.utc).date()


def midnight(day):
    """date -> Timestamp at 00:00, for comparing against created_at."""
    return pd.Timestamp(datetime(day.year, day.month, day.day))


def fixed_window(key, today):
    """(start, end) for a fixed key. end is exclusive: the start of the next day."""
    if key == "All":
        return None, None
    if key == "1Y":
        # The current month plus the 11 months before it, from the 1st.
        year, month = today.year, today.month - 11
        if month < 1:
            year, month = year - 1, month + 12
        start = date(year, month, 1)
    else:
        # Today counts as one of the days, so 7D is today plus the 6 before.
        start = today - timedelta(days=6 if key == "7D" else 29)
    return midnight(start), midnight(today + timedelta(days=1))


def custom_window(date_pair):
    """(start, end) for a Custom pair. end_date is inclusive, so go to the next day."""
    start, end = date_pair
    return midnight(start), midnight(end + timedelta(days=1))


def resolve_windows(date_pair, today):
    """Work out every window once, as {key: (start, end)}.

    The single place that knows what a window key means. Any KPI, now or later,
    takes its rows from here.
    """
    if date_pair is not None:
        return {"Custom": custom_window(date_pair)}
    return {key: fixed_window(key, today) for key in FIXED_KEYS}


def select_window(orgs, start, end):
    """The organizations created inside one window. None bounds mean everything."""
    if start is None:
        return orgs
    return orgs[(orgs["created_at"] >= start) & (orgs["created_at"] < end)]


# ----------------------------------------------------------------- the KPIs


def kpi_total_organizations(window):
    """Organizations created in the window."""
    return int(len(window))


def kpi_total_collaborators(window):
    """Those organizations flagged as collaborators."""
    return int(window["is_collaborator"].sum()) if len(window) else 0


def kpi_total_contributors(window):
    """Those organizations flagged as contributors."""
    return int(window["is_contributor"].sum()) if len(window) else 0


def kpi_avg_org_rating(window):
    """Average rating to 1 decimal, ignoring organizations without one.

    None when nothing in the window has a rating, which covers both an empty
    window and a window where every organization is unrated.
    """
    if not len(window):
        return None
    rated = window["org_rating"].dropna()
    if rated.empty:
        return None
    return round(float(rated.mean()), 1)


#: Add a KPI by adding an entry. Nothing else changes, and the order here is
#: the order of the keys in the response.
KPI_CALCULATORS = (
    ("total_organizations", kpi_total_organizations),
    ("total_collaborators", kpi_total_collaborators),
    ("total_contributors", kpi_total_contributors),
    ("avg_org_rating", kpi_avg_org_rating),
)


def build_kpis(window):
    """Run every registered KPI over one window's organizations."""
    return {name: calculate(window) for name, calculate in KPI_CALCULATORS}


def build_body(filtered, windows):
    """The response body: one set of KPIs per window key."""
    return {
        key: build_kpis(select_window(filtered, start, end))
        for key, (start, end) in windows.items()
    }


# ------------------------------------------------------------- the response


def build_response(status_code, body):
    """Same response format as the other analytics lambdas."""
    return {"statusCode": status_code, "headers": HEADERS, "body": json.dumps(body)}


def lambda_handler(event, context):
    """Lambda entry point."""
    # One try for the whole pipeline, with BadRequestError listed first so bad
    # input is still a 400 and everything else is a 500 with the message the
    # issue specifies. Per-step handlers were easy to get wrong: an earlier
    # version guarded only BadRequestError around the country lookup, so a
    # countries.csv missing its country_id column raised KeyError straight out
    # of the handler instead of returning 500.
    try:
        body = parse_event_body(event)
        # Everything that can be checked without the CSVs is checked first, so
        # a malformed request is a 400 even when mock_data is missing. Only
        # "Unknown country" needs the data, and it runs after the load for that
        # reason. Moving the load earlier would turn most of these 400s into
        # 500s.
        country_needle = parse_country(body)
        date_pair = parse_date_pair(body)
        org_type = parse_org_type(body)

        orgs, states, countries = load_organizations()
        country_id = resolve_country_id(countries, country_needle)

        filtered = apply_filters(orgs, states, country_id, org_type)
        windows = resolve_windows(date_pair, utc_today())
        return build_response(200, build_body(filtered, windows))
    except BadRequestError as exc:
        return build_response(400, {"error": str(exc)})
    except Exception:
        logger.exception("Organization KPI analytics failed")
        return build_response(500, {"error": "Internal server error"})
