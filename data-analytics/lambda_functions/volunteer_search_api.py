"""Find Volunteer API for issue #717; entry point: lambda_handler(event, context).

API Gateway must authenticate the caller and provide the application's user_id
in authorizer.user_id, authorizer.lambda.user_id, or the user_id/custom:user_id
claim of a REST or HTTP API authorizer. Body/header identities are never trusted.

Local CSV mode: set VOLUNTEER_SEARCH_DATA_DIR to data-analytics/sql (or a directory
containing the eight CSVs in COLUMNS). Requires the existing pandas dependency.
PostgreSQL mode (default): uses psycopg2 and DB_HOST, DB_NAME, DB_USER, DB_PASSWORD,
DB_PORT (default 5432), DB_SCHEMA (default virginia_dev_saayam_rdbms). For older
schemas, VOLUNTEER_SEARCH_TABLES can map logical to physical table names as JSON,
e.g. {"requests":"request","countries":"country",
      "help_category":"help_categories","volunteer_ratings":"volunteer_rating"}.
No database or AWS resources are created or modified.

Run locally from the repository root:
    python "data-analytics/lambda_functions/Task 717/volunteer_search_api.py" \
        --event-file PATH_TO_API_GATEWAY_EVENT.json
The CLI defaults to the repository CSVs and prints only status/counts/errors.
Use --event-file - to read the event from stdin. The handler returns the complete
API response, but neither it nor the CLI logs queries, contacts, or tokens.

This task folder is the local working location requested by the contributor.
The single file can be placed directly in data-analytics/lambda_functions when
preparing the issue's deliverable; no companion modules or mock data are needed.
"""

import argparse
import base64
import binascii
import json
import os
import re
import sys
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path


COLUMNS = {
    "requests": ("req_id", "lead_volunteer_id", "beneficiary_id"),
    "volunteer_details": ("user_id",),
    "users": (
        "user_id", "user_status_id", "full_name", "first_name", "last_name",
        "primary_email_address", "primary_phone_number", "city_name", "country_id",
    ),
    "countries": ("country_id", "country_code"),
    "user_skills": ("user_id", "cat_id", "last_updated_at"),
    "help_category": ("cat_id", "cat_name"),
    "volunteers_assigned": ("req_id", "volunteer_id"),
    "volunteer_ratings": ("user_id", "rating"),
}
RATING_VALUES = {
    "POOR": 1, "BELOW_AVERAGE": 2, "AVERAGE": 3, "GOOD": 4, "EXCELLENT": 5,
}
HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,Authorization",
    "Access-Control-Allow-Methods": "POST,OPTIONS",
}
LEAD_ONLY_ERROR = "Only the lead volunteer for this request can search for volunteers"
EMAIL_PATTERN = re.compile(r"[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+")


class RequestError(ValueError):
    """A public validation or authorization failure containing no request data."""

    def __init__(self, status: int, message: str):
        """Associate a fixed public message with its HTTP status."""
        super().__init__(message)
        self.status = status


def response(status: int, payload: dict) -> dict:
    """Use the analytics API envelope on both successful and failed requests."""
    return {
        "statusCode": status,
        "headers": dict(HEADERS),
        "body": json.dumps(payload, allow_nan=False),
    }


def phone_digits(value: str) -> str:
    """Remove country prefixes' punctuation and other non-ASCII-digit formatting."""
    return re.sub(r"[^0-9]", "", value)


def validate_request(event: dict) -> tuple[str, str, str]:
    """Parse the body and validate all search input before accessing any data."""
    body = event.get("body")
    if event.get("isBase64Encoded") is True and isinstance(body, str):
        try:
            body = base64.b64decode(body, validate=True).decode("utf-8")
        except (ValueError, binascii.Error, UnicodeError):
            raise RequestError(400, "Request body must be valid JSON") from None
    if body is None or body == {} or (isinstance(body, str) and not body.strip()):
        raise RequestError(400, "Request body is required")
    if isinstance(body, str):
        try:
            body = json.loads(body)
        except (ValueError, RecursionError):
            raise RequestError(400, "Request body must be valid JSON") from None
    if not isinstance(body, dict):
        raise RequestError(400, "Request body must be a JSON object")
    if not body:
        raise RequestError(400, "Request body is required")

    request_id = body.get("request_id")
    if not isinstance(request_id, str) or not request_id.strip():
        raise RequestError(400, "request_id is required and must be text")
    field = body.get("search_field")
    if not isinstance(field, str) or field not in MATCHERS:
        raise RequestError(400, "search_field must be name, email or phone")
    query = body.get("query")
    if not isinstance(query, str) or not query.strip():
        raise RequestError(400, "query is required and must be text")
    query = query.strip()
    if field == "name" and len(query) < 3:
        raise RequestError(400, "Name query must contain at least 3 characters")
    if field == "email" and not EMAIL_PATTERN.fullmatch(query):
        raise RequestError(400, "query must be a valid email address")
    if field == "phone" and len(phone_digits(query)) < 7:
        raise RequestError(400, "Phone query must contain at least 7 digits")
    # Request IDs are opaque: look them up exactly as supplied, without a regex.
    return request_id, field, query


def caller_id(event: dict) -> str:
    """Accept only an unambiguous application user ID from a trusted authorizer."""
    context = event.get("requestContext")
    auth = context.get("authorizer") if isinstance(context, dict) else None
    if not isinstance(auth, dict):
        raise RequestError(401, "Missing or invalid caller")
    sources = [auth, auth.get("lambda"), auth.get("claims")]
    jwt = auth.get("jwt")
    if isinstance(jwt, dict):
        sources.append(jwt.get("claims"))
    identities = set()
    for source in sources:
        if not isinstance(source, dict):
            continue
        for key in ("user_id", "custom:user_id"):
            if key not in source:
                continue
            value = source[key]
            if (not isinstance(value, str) or not value.strip()
                    or value != value.strip() or any(ord(c) < 32 for c in value)):
                raise RequestError(401, "Missing or invalid caller")
            identities.add(value)
    if len(identities) != 1:
        raise RequestError(401, "Missing or invalid caller")
    return identities.pop()


class CsvSource:
    """Read only allowed columns from the local, explicitly selected CSV directory."""

    def __init__(self, directory: Path):
        """Keep data location independent of the current working directory."""
        self.directory = directory

    def read(self, table: str, **filters) -> list[dict]:
        """Project columns at ingestion; preserve IDs and category codes as text."""
        import pandas as pd

        columns = list(COLUMNS[table])
        if any(key not in columns for key in filters):
            raise ValueError("Invalid data filter")
        frame = pd.read_csv(
            self.directory / f"{table}.csv", usecols=columns, dtype=str,
            encoding="utf-8-sig", keep_default_na=False,
            na_values=["", "NaN", "nan", "NULL", "null"],
        )
        for key, values in filters.items():
            frame = frame[frame[key].isin(values)]
        # pandas 3's string dtype retains NaN unless converted to object first.
        return frame.astype(object).where(frame.notna(), None).to_dict(orient="records")


class PostgresSource:
    """Read whitelisted columns using bound values and quoted SQL identifiers."""

    def __init__(self, connection):
        """Load schema/table configuration once per invocation."""
        self.connection = connection
        self.schema = os.environ.get("DB_SCHEMA", "virginia_dev_saayam_rdbms")
        self.table_names = json.loads(os.environ.get("VOLUNTEER_SEARCH_TABLES", "{}"))
        if (not isinstance(self.table_names, dict)
                or any(key not in COLUMNS for key in self.table_names)
                or any(not isinstance(value, str) or not value
                       for value in self.table_names.values())):
            raise ValueError("Invalid table configuration")

    def read(self, table: str, **filters) -> list[dict]:
        """Load a projection, narrowing requests and users before fetching rows."""
        from psycopg2 import sql

        columns = COLUMNS[table]
        if any(key not in columns for key in filters):
            raise ValueError("Invalid data filter")
        statement = sql.SQL("SELECT {} FROM {}.{}").format(
            sql.SQL(", ").join(map(sql.Identifier, columns)),
            sql.Identifier(self.schema),
            sql.Identifier(self.table_names.get(table, table)),
        )
        parameters = []
        if filters:
            clauses = []
            for key, values in filters.items():
                clauses.append(sql.SQL("{} = ANY(%s)").format(sql.Identifier(key)))
                parameters.append(list(values))
            statement += sql.SQL(" WHERE ") + sql.SQL(" AND ").join(clauses)
        with self.connection.cursor() as cursor:
            cursor.execute(statement, parameters)
            return [
                {key: None if value is None else str(value)
                 for key, value in zip(columns, row)}
                for row in cursor.fetchall()
            ]


@contextmanager
def data_source():
    """Select local CSVs explicitly, otherwise open and close a read-only DB session."""
    directory = os.environ.get("VOLUNTEER_SEARCH_DATA_DIR")
    if directory:
        yield CsvSource(Path(directory))
        return
    import psycopg2

    connection = psycopg2.connect(
        host=os.environ["DB_HOST"], dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"],
        port=os.environ.get("DB_PORT", "5432"), connect_timeout=10,
    )
    try:
        connection.set_session(readonly=True, isolation_level="REPEATABLE READ")
        with connection.cursor() as cursor:
            cursor.execute("SET LOCAL statement_timeout = '15s'")
        yield PostgresSource(connection)
    finally:
        connection.close()


def optional_text(value) -> str | None:
    """Represent blank data as null while preserving stored nonempty text."""
    return value if isinstance(value, str) and value.strip() else None


def search_by_name(user: dict, query: str) -> tuple[bool, bool]:
    """Match literal prefixes of full, first, or last name and mark exact matches."""
    needle = query.casefold()
    names = [(user[key] or "").strip().casefold()
             for key in ("full_name", "first_name", "last_name")]
    return any(name.startswith(needle) for name in names), needle in names


def search_by_email(user: dict, query: str) -> tuple[bool, bool]:
    """Match the stored primary email exactly, ignoring case."""
    matches = (user["primary_email_address"] or "").casefold() == query.casefold()
    return matches, matches


def search_by_phone(user: dict, query: str) -> tuple[bool, bool]:
    """Match a seven-to-ten-digit suffix; longer queries use their last ten digits."""
    stored = phone_digits(user["primary_phone_number"] or "")
    digits = phone_digits(query)
    return stored.endswith(digits[-10:]), stored == digits


MATCHERS = {"name": search_by_name, "email": search_by_email, "phone": search_by_phone}


def skill_timestamp(value: str | None) -> datetime:
    """Compare timestamps in UTC; absent or malformed dates rank behind real ones."""
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except (AttributeError, ValueError, OverflowError):
        return datetime.min.replace(tzinfo=timezone.utc)


def causes_by_user(skills: list[dict], categories: list[dict]) -> dict:
    """Choose the latest mapped non-placeholder skill, breaking ties by text cat_id."""
    names = {row["cat_id"]: optional_text(row["cat_name"]) for row in categories}
    selected = {}
    for row in skills:
        category = row["cat_id"]
        if category in (None, "0.0.0.0.0") or category not in names:
            continue
        updated = skill_timestamp(row["last_updated_at"])
        previous = selected.get(row["user_id"])
        if (previous is None or updated > previous[0]
                or (updated == previous[0] and category < previous[1])):
            selected[row["user_id"]] = (updated, category)
    return {user: names[category] for user, (_, category) in selected.items()}


def ratings_by_user(rows: list[dict]) -> dict:
    """Average only mapped ratings across requests, rounding half up to one decimal."""
    totals = {}
    for row in rows:
        score = RATING_VALUES.get(row["rating"])
        if score is not None:
            total, count = totals.get(row["user_id"], (0, 0))
            totals[row["user_id"]] = (total + score, count + 1)
    return {
        user: float((Decimal(total) / Decimal(count)).quantize(
            Decimal("0.1"), rounding=ROUND_HALF_UP,
        ))
        for user, (total, count) in totals.items()
    }


def find_volunteers(source, request: dict, caller: str, field: str, query: str) -> list:
    """Search eligible volunteers, then enrich matches without multiplying rows."""
    volunteer_ids = {row["user_id"] for row in source.read("volunteer_details")}
    excluded = {None, caller, request["beneficiary_id"]}
    volunteer_ids.difference_update(excluded)
    if not volunteer_ids:
        return []
    matches = {}
    match = MATCHERS[field]
    for user in source.read("users", user_id=volunteer_ids):
        if user["user_status_id"] != "1":
            continue
        found, exact = match(user, query)
        if found:
            matches[user["user_id"]] = (user, exact)
    if not matches:
        return []

    ids = set(matches)
    causes = causes_by_user(
        source.read("user_skills", user_id=ids), source.read("help_category"),
    )
    ratings = ratings_by_user(source.read("volunteer_ratings", user_id=ids))
    countries = {row["country_id"]: optional_text(row["country_code"])
                 for row in source.read("countries") if row["country_id"] is not None}
    assigned = {row["volunteer_id"] for row in source.read(
        "volunteers_assigned", req_id=[request["req_id"]], volunteer_id=ids,
    )}
    ordered = sorted(matches.values(), key=lambda pair: (
        not pair[1], optional_text(pair[0]["full_name"]) is None,
        (pair[0]["full_name"] or "").strip().casefold(), pair[0]["user_id"],
    ))
    volunteers = []
    for user, _ in ordered:
        user_id = user["user_id"]
        city = optional_text(user["city_name"])
        country = countries.get(user["country_id"])
        location = ", ".join(part.strip() for part in (city, country) if part) or None
        volunteers.append({
            "volunteer_id": user_id,
            "name": optional_text(user["full_name"]),
            "cause": causes.get(user_id),
            "location": location,
            "rating": ratings.get(user_id),
            "phone": optional_text(user["primary_phone_number"]),
            "email": optional_text(user["primary_email_address"]),
            "already_assigned": user_id in assigned,
        })
    return volunteers


def lambda_handler(event, context) -> dict:
    """Validate and authorize once before dispatching any volunteer search."""
    if not isinstance(event, dict):
        return response(400, {"error": "Request body is required"})
    request_context = event.get("requestContext")
    http = request_context.get("http") if isinstance(request_context, dict) else None
    method = http.get("method") if isinstance(http, dict) else event.get("httpMethod")
    if method == "OPTIONS":
        return response(200, {})
    try:
        request_id, field, query = validate_request(event)
        caller = caller_id(event)
        with data_source() as source:
            requests = source.read("requests", req_id=[request_id])
            if not requests:
                raise RequestError(400, "Request does not exist")
            if len(requests) != 1:
                raise RuntimeError("Request identifier is not unique")
            request = requests[0]
            if caller != request["lead_volunteer_id"]:
                raise RequestError(403, LEAD_ONLY_ERROR)
            volunteers = find_volunteers(source, request, caller, field, query)
        return response(200, {
            "request_id": request_id, "search_field": field, "query": query,
            "total": len(volunteers), "volunteers": volunteers,
        })
    except RequestError as exc:
        return response(exc.status, {"error": str(exc)})
    except Exception:
        # Database/CSV exception details may contain contacts, SQL values or secrets.
        return response(500, {"error": "Internal server error"})


def main() -> int:
    """Invoke the actual handler locally and print a privacy-safe result summary."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--event-file", required=True, help="Gateway JSON event, or - for stdin")
    default_data = Path(__file__).resolve().parent.parent.parent / "sql"
    if not default_data.is_dir():
        default_data = Path(__file__).resolve().parent.parent / "sql"
    parser.add_argument("--data-dir", type=Path, default=default_data)
    args = parser.parse_args()
    os.environ["VOLUNTEER_SEARCH_DATA_DIR"] = str(args.data_dir.resolve())
    try:
        if args.event_file == "-":
            event = json.load(sys.stdin)
        else:
            with Path(args.event_file).open(encoding="utf-8-sig") as stream:
                event = json.load(stream)
        result = lambda_handler(event, None)
    except (OSError, ValueError, RecursionError):
        result = response(400, {"error": "Event file must contain valid JSON"})
    body = json.loads(result["body"])
    summary = {"statusCode": result["statusCode"]}
    if "error" in body:
        summary["error"] = body["error"]
    if "total" in body:
        summary["total"] = body["total"]
        summary["already_assigned_total"] = sum(
            volunteer["already_assigned"] for volunteer in body["volunteers"]
        )
    print(json.dumps(summary, allow_nan=False))
    return 0 if result["statusCode"] < 400 else 1


if __name__ == "__main__":
    raise SystemExit(main())
