"""Lead-only Find Volunteer API for Request Details (issue #717).

The API Gateway authorizer must supply the application's user_id in its context.
For local checks, set VOLUNTEER_SEARCH_DATA_DIR to a directory of table CSVs.
The deployed path uses the analytics database credentials in SSM.
"""

import csv
import json
import os
import re
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path


SCHEMA = os.getenv("VOLUNTEER_SEARCH_SCHEMA", "virginia_dev_saayam_rdbms")
TABLES = {
    "requests": ("req_id", "lead_volunteer_id", "beneficiary_id"),
    "volunteer_details": ("user_id",),
    "users": ("user_id", "user_status_id", "full_name", "first_name", "last_name",
              "primary_email_address", "primary_phone_number", "city_name", "country_id"),
    "countries": ("country_id", "country_code"),
    "user_skills": ("user_id", "cat_id", "last_updated_at"),
    "help_category": ("cat_id", "cat_name"),
    "volunteers_assigned": ("req_id", "volunteer_id"),
    "volunteer_ratings": ("user_id", "rating"),
}
RATINGS = {"POOR": 1, "BELOW_AVERAGE": 2, "AVERAGE": 3, "GOOD": 4, "EXCELLENT": 5}
HEADERS = {"Content-Type": "application/json", "Access-Control-Allow-Origin": "*",
           "Access-Control-Allow-Headers": "Content-Type,Authorization",
           "Access-Control-Allow-Methods": "POST,OPTIONS"}
LEAD_ERROR = "Only the lead volunteer for this request can search for volunteers"
EMAIL = re.compile(r"[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+\Z")


class ApiError(Exception):
    def __init__(self, status, message):
        self.status = status
        self.message = message


def respond(status, body):
    return {"statusCode": status, "headers": HEADERS,
            "body": json.dumps(body, allow_nan=False)}


def caller_id(event):
    context = event.get("requestContext")
    auth = context.get("authorizer") if isinstance(context, dict) else None
    if not isinstance(auth, dict):
        raise ApiError(401, "Missing or invalid caller")
    candidates = [auth, auth.get("lambda"), auth.get("claims")]
    jwt = auth.get("jwt")
    if isinstance(jwt, dict):
        candidates.append(jwt.get("claims"))
    ids = set()
    for source in candidates:
        if isinstance(source, dict):
            for key in ("user_id", "custom:user_id"):
                if key in source:
                    value = source[key]
                    if not isinstance(value, str) or not value.strip() or value != value.strip():
                        raise ApiError(401, "Missing or invalid caller")
                    ids.add(value)
    if len(ids) != 1:
        raise ApiError(401, "Missing or invalid caller")
    return ids.pop()


def digits(value):
    return re.sub(r"[^0-9]", "", value or "")


def parse_body(event):
    body = event.get("body")
    if body is None or body == {} or body == "":
        raise ApiError(400, "Request body is required")
    if isinstance(body, str):
        try:
            body = json.loads(body)
        except (ValueError, RecursionError):
            raise ApiError(400, "Request body must be valid JSON") from None
    if not isinstance(body, dict):
        raise ApiError(400, "Request body must be a JSON object")
    request_id, field, query = (body.get(key) for key in
                                ("request_id", "search_field", "query"))
    if not isinstance(request_id, str) or not request_id.strip():
        raise ApiError(400, "request_id is required and must be text")
    if field not in ("name", "email", "phone"):
        raise ApiError(400, "search_field must be name, email or phone")
    if not isinstance(query, str) or not query.strip():
        raise ApiError(400, "query is required and must be text")
    query = query.strip()
    if field == "name" and len(query) < 3:
        raise ApiError(400, "Name query must contain at least 3 characters")
    if field == "email" and not EMAIL.fullmatch(query):
        raise ApiError(400, "query must be a valid email address")
    if field == "phone" and len(digits(query)) < 7:
        raise ApiError(400, "Phone query must contain at least 7 digits")
    return request_id, field, query


class DataSource:
    """Load only the columns needed by the response and lead check."""

    def __init__(self, connection=None, directory=None):
        self.connection = connection
        self.directory = directory

    def read(self, table, **filters):
        columns = TABLES[table]
        if any(key not in columns for key in filters):
            raise ValueError("Invalid data filter")
        if self.directory is not None:
            with (self.directory / (table + ".csv")).open(newline="", encoding="utf-8-sig") as stream:
                reader = csv.DictReader(stream)
                rows = ({key: row[key] if row[key] not in ("", "NULL", "null") else None
                         for key in columns} for row in reader)
                return [row for row in rows if all(row[key] in values
                        for key, values in filters.items())]
        from psycopg2 import sql

        query = sql.SQL("SELECT {} FROM {}.{}").format(
            sql.SQL(", ").join(map(sql.Identifier, columns)),
            sql.Identifier(SCHEMA), sql.Identifier(table))
        parameters = []
        if filters:
            query += sql.SQL(" WHERE ") + sql.SQL(" AND ").join(
                sql.SQL("{} = ANY(%s)").format(sql.Identifier(key)) for key in filters)
            parameters = [list(values) for values in filters.values()]
        with self.connection.cursor() as cursor:
            cursor.execute(query, parameters)
            return [dict(zip(columns, (None if value is None else str(value)
                                       for value in values))) for values in cursor.fetchall()]


@contextmanager
def data_source():
    directory = os.getenv("VOLUNTEER_SEARCH_DATA_DIR")
    if directory:
        yield DataSource(directory=Path(directory))
        return
    import boto3
    import psycopg2

    parameter = boto3.client("ssm", region_name="us-east-1").get_parameter(
        Name="/dev/saayam/db/Virginia/Analytics/user", WithDecryption=True)
    credentials = json.loads(parameter["Parameter"]["Value"])
    connection = psycopg2.connect(host=credentials["HOST"],
                                  dbname=credentials["DATABASE NAME"],
                                  user=credentials["USERNAME"],
                                  password=credentials["PASSWORD"],
                                  port=credentials["PORT"], sslmode="require")
    try:
        connection.set_session(readonly=True, isolation_level="REPEATABLE READ")
        yield DataSource(connection=connection)
    finally:
        connection.close()


def search_name(user, query):
    names = [(user[key] or "").strip().casefold()
             for key in ("full_name", "first_name", "last_name")]
    needle = query.casefold()
    return any(name.startswith(needle) for name in names), needle in names


def search_email(user, query):
    match = (user["primary_email_address"] or "").casefold() == query.casefold()
    return match, match


def search_phone(user, query):
    stored, wanted = digits(user["primary_phone_number"]), digits(query)
    return stored.endswith(wanted[-10:]), stored == wanted


SEARCH = {"name": search_name, "email": search_email, "phone": search_phone}


def optional(value):
    return value if isinstance(value, str) and value.strip() else None


def timestamp(value):
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed
    except (AttributeError, ValueError):
        return datetime.min.replace(tzinfo=timezone.utc)


def causes(source, ids):
    categories = {row["cat_id"]: optional(row["cat_name"])
                  for row in source.read("help_category")}
    selected = {}
    for row in source.read("user_skills", user_id=ids):
        category = row["cat_id"]
        if category == "0.0.0.0.0" or category not in categories:
            continue
        ranking = (timestamp(row["last_updated_at"]), category)
        current = selected.get(row["user_id"])
        if current is None or ranking[0] > current[0] or (ranking[0] == current[0] and ranking[1] < current[1]):
            selected[row["user_id"]] = ranking
    return {user: categories[item[1]] for user, item in selected.items()}


def ratings(source, ids):
    totals = {}
    for row in source.read("volunteer_ratings", user_id=ids):
        score = RATINGS.get(row["rating"])
        if score is not None:
            total, count = totals.get(row["user_id"], (0, 0))
            totals[row["user_id"]] = (total + score, count + 1)
    return {user: float((Decimal(total) / count).quantize(Decimal("0.1"),
                   rounding=ROUND_HALF_UP)) for user, (total, count) in totals.items()}


def find_volunteers(source, request, caller, field, query):
    eligible = {row["user_id"] for row in source.read("volunteer_details")}
    eligible.difference_update((caller, request["beneficiary_id"], None))
    matches = []
    for user in source.read("users", user_id=eligible) if eligible else []:
        if user["user_status_id"] == "1":
            matched, exact = SEARCH[field](user, query)
            if matched:
                matches.append((user, exact))
    if not matches:
        return []
    ids = {user["user_id"] for user, _ in matches}
    cause = causes(source, ids)
    rating = ratings(source, ids)
    country = {row["country_id"]: optional(row["country_code"])
               for row in source.read("countries")}
    assigned = {row["volunteer_id"] for row in source.read(
        "volunteers_assigned", req_id=[request["req_id"]], volunteer_id=ids)}
    matches.sort(key=lambda pair: (not pair[1], (pair[0]["full_name"] or "").casefold(),
                                   pair[0]["user_id"]))
    result = []
    for user, _ in matches:
        user_id = user["user_id"]
        location = ", ".join(part.strip() for part in
                             (optional(user["city_name"]), country.get(user["country_id"]))
                             if part) or None
        result.append({"volunteer_id": user_id, "name": optional(user["full_name"]),
                       "cause": cause.get(user_id), "location": location,
                       "rating": rating.get(user_id),
                       "phone": optional(user["primary_phone_number"]),
                       "email": optional(user["primary_email_address"]),
                       "already_assigned": user_id in assigned})
    return result


def lambda_handler(event, context):
    """Validate and authorize before loading any volunteer search data."""
    try:
        if not isinstance(event, dict):
            raise ApiError(400, "Request body is required")
        caller = caller_id(event)
        request_id, field, query = parse_body(event)
        with data_source() as source:
            requests = source.read("requests", req_id=[request_id])
            if not requests:
                raise ApiError(400, "Request does not exist")
            request = requests[0]
            if caller != request["lead_volunteer_id"]:
                raise ApiError(403, LEAD_ERROR)
            volunteers = find_volunteers(source, request, caller, field, query)
        return respond(200, {"request_id": request_id, "search_field": field,
                             "query": query, "total": len(volunteers),
                             "volunteers": volunteers})
    except ApiError as error:
        return respond(error.status, {"error": error.message})
    except Exception:
        # Database exceptions can contain values or connection details.
        return respond(500, {"error": "Internal server error"})
