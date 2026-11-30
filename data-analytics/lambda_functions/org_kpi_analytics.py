"""Organization dashboard KPIs from the three CSVs packaged beside this Lambda."""

import csv
import json
import logging
import re
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "mock_data"
HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,Authorization",
    "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
}
TRUE_VALUES = {"true", "1", "t", "yes"}


class BadRequest(ValueError):
    """A client request failed validation."""


def parse_body(event):
    body = event.get("body", event) if isinstance(event, dict) else event
    if body is None or isinstance(body, str) and not body.strip():
        return {}
    if isinstance(body, str):
        try:
            body = json.loads(body)
        except ValueError as exc:
            raise BadRequest("Request body is not valid JSON") from exc
    if not isinstance(body, dict):
        raise BadRequest("Request body must be a JSON object")
    return body


def parse_day(value, key):
    if value is None or isinstance(value, str) and not value.strip():
        return None
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value.strip()):
        raise BadRequest(f"{key} must be a date in YYYY-MM-DD format")
    try:
        return date.fromisoformat(value.strip())
    except ValueError as exc:
        raise BadRequest(f"{key} is not a real calendar date") from exc


def time_windows(body, today):
    """Inclusive UTC dates. The year bucket includes the current and prior 11 months."""
    start = parse_day(body.get("start_date"), "start_date")
    end = parse_day(body.get("end_date"), "end_date")
    if (start is None) != (end is None):
        raise BadRequest("start_date and end_date must be sent together")
    if start is not None:
        if start > end:
            raise BadRequest("start_date must be on or before end_date")
        return {"Custom": (start, end)}
    year_start = date(today.year - 1, today.month + 1, 1) if today.month < 12 else date(today.year, 1, 1)
    return {
        "7D": (today - timedelta(days=6), today),
        "30D": (today - timedelta(days=29), today),
        "1Y": (year_start, today),
        "All": (None, None),
    }


def csv_rows(filename):
    with (DATA_DIR / filename).open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def country_key(value):
    return " ".join(value.replace("_", " ").split()).upper()


def type_key(value):
    return value.strip().lower().replace("-", "_").replace(" ", "_")


def utc_day(value):
    try:
        stamp = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        if stamp.tzinfo is not None:
            stamp = stamp.astimezone(timezone.utc)
        return stamp.date()
    except (AttributeError, ValueError, OverflowError):
        return None


def filtered_organizations(body):
    country = body.get("country")
    org_type = body.get("organization_type")
    if any(v is not None and not isinstance(v, str) for v in (country, org_type)):
        raise BadRequest("country and organization_type must be text")
    country = country_key(country or "")
    org_type = type_key(org_type or "")
    if org_type not in ("", "all", "non_profit", "for_profit"):
        raise BadRequest("organization_type must be non_profit, for_profit or ALL")

    state_ids = None
    if country and country != "ALL":
        country_ids = {
            row["country_id"] for row in csv_rows("countries.csv")
            if country in (country_key(row["country_name"]), country_key(row["country_code"]))
        }
        if not country_ids:
            raise BadRequest("Unknown country")
        state_ids = {
            row["state_id"] for row in csv_rows("states.csv") if row["country_id"] in country_ids
        }

    selected = []
    for row in csv_rows("organizations.csv"):
        if state_ids is not None and row["state_id"] not in state_ids:
            continue
        if org_type not in ("", "all") and type_key(row["org_type"]) != org_type:
            continue
        day = utc_day(row["created_at"])
        if day is not None:
            selected.append((day, row))
    return selected


def total_organizations(rows):
    return len(rows)


def total_collaborators(rows):
    return sum(row["is_collaborator"].strip().lower() in TRUE_VALUES for row in rows)


def total_contributors(rows):
    return sum(row["is_contributor"].strip().lower() in TRUE_VALUES for row in rows)


def avg_org_rating(rows):
    ratings = []
    for row in rows:
        try:
            rating = Decimal(row["org_rating"])
        except (InvalidOperation, TypeError):
            continue
        if rating.is_finite():
            ratings.append(rating)
    if not ratings:
        return None
    average = sum(ratings) / len(ratings)
    return float(average.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def window_kpis(organizations, start, end):
    rows = [row for day, row in organizations
            if (start is None or day >= start) and (end is None or day <= end)]
    return {
        "total_organizations": total_organizations(rows),
        "total_collaborators": total_collaborators(rows),
        "total_contributors": total_contributors(rows),
        "avg_org_rating": avg_org_rating(rows),
    }


def response(status, payload):
    return {"statusCode": status, "headers": HEADERS, "body": json.dumps(payload)}


def lambda_handler(event, context):
    try:
        body = parse_body(event)
        windows = time_windows(body, datetime.now(timezone.utc).date())
        organizations = filtered_organizations(body)
        return response(200, {
            name: window_kpis(organizations, start, end)
            for name, (start, end) in windows.items()
        })
    except BadRequest as exc:
        return response(400, {"error": str(exc)})
    except Exception:
        logging.exception("Organization KPI analytics failed")
        return response(500, {"error": "Internal server error"})
