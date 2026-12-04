"""Find Volunteer search for Request Details -> Volunteers (#717).

The lead volunteer of a request searches for another volunteer to add, by name,
email or phone. Every match is returned (exact matches first, then by name);
the page does its own paging. Volunteers already assigned to the request come
back with already_assigned = true.

Data comes from the users, volunteer_details, countries, user_skills,
help_category, requests, volunteers_assigned and volunteer_ratings CSVs in the
mock_data folder next to this file. Only the columns this API needs are read.
No environment variables are needed.

The search text, phone numbers, emails and tokens are never logged.
"""

import json
import logging
import os
import re

import pandas as pd

logger = logging.getLogger(__name__)

SEARCH_FIELDS = ("name", "email", "phone")
MIN_NAME_LENGTH = 3
MIN_PHONE_DIGITS = 7
PHONE_MATCH_DIGITS = 10
ACTIVE_STATUS = "1"
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
RATING_STARS = {"POOR": 1, "BELOW_AVERAGE": 2, "AVERAGE": 3, "GOOD": 4, "EXCELLENT": 5}
MOCK_DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mock_data")

# table -> (accepted file names, the only columns we read)
TABLES = {
    "users": (
        ("users.csv",),
        ("user_id", "user_status_id", "full_name", "first_name", "last_name",
         "primary_email_address", "primary_phone_number", "city_name", "country_id"),
    ),
    "volunteer_details": (("volunteer_details.csv", "volunteer_detail.csv"), ("user_id",)),
    "countries": (("countries.csv", "country.csv"), ("country_id", "country_code")),
    "user_skills": (("user_skills.csv",), ("user_id", "cat_id", "last_updated_at")),
    "help_category": (("help_category.csv", "help_categories.csv"), ("cat_id", "cat_name")),
    "requests": (("requests.csv",), ("req_id", "lead_volunteer_id", "beneficiary_id")),
    "volunteers_assigned": (("volunteers_assigned.csv",), ("req_id", "volunteer_id")),
    "volunteer_ratings": (
        ("volunteer_ratings.csv", "volunteer_rating.csv"),
        ("user_id", "req_id", "rating"),
    ),
}

HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,Authorization",
    "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
}


class BadRequestError(ValueError):
    """Bad input in the request (400)."""


class UnauthorizedError(Exception):
    """Missing or invalid caller (401)."""


class ForbiddenError(Exception):
    """Caller is not the lead volunteer for the request (403)."""


class DataSourceError(RuntimeError):
    """Missing file or column on our side (500)."""


# ---------- request checks (done once, before any search) ----------

def parse_event_body(event):
    """Get the request dict out of the Lambda event. Body can be a string or an object."""
    body = event.get("body", event) if isinstance(event, dict) else event
    if body is None or body == "" or body == {}:
        raise BadRequestError("Request body is required")
    if isinstance(body, str):
        try:
            body = json.loads(body)
        except json.JSONDecodeError:
            raise BadRequestError("Request body is not valid JSON") from None
    if not isinstance(body, dict) or not body:
        raise BadRequestError("Request body must be a JSON object")
    return body


def digits_only(text):
    """Keep only the digits, so +1 (763) 502-6781 and +17635026781 compare the same."""
    return re.sub(r"\D", "", str(text))


def check_name_query(query):
    if len(query) < MIN_NAME_LENGTH:
        raise BadRequestError(f"query must be at least {MIN_NAME_LENGTH} characters for a name search")


def check_email_query(query):
    if not EMAIL_PATTERN.match(query):
        raise BadRequestError("query must be a valid email address")


def check_phone_query(query):
    if len(digits_only(query)) < MIN_PHONE_DIGITS:
        raise BadRequestError(f"query must have at least {MIN_PHONE_DIGITS} digits for a phone search")


QUERY_CHECKS = {
    "name": check_name_query,
    "email": check_email_query,
    "phone": check_phone_query,
}


def validate_request(body):
    """Returns request_id, search_field and the trimmed query, or raises a 400."""
    request_id = body.get("request_id")
    if not isinstance(request_id, str) or not request_id.strip():
        raise BadRequestError("request_id is required")

    search_field = body.get("search_field")
    search_field = search_field.strip().lower() if isinstance(search_field, str) else ""
    if search_field not in SEARCH_FIELDS:
        raise BadRequestError("search_field must be name, email or phone")

    query = body.get("query")
    if not isinstance(query, str) or not query.strip():
        raise BadRequestError("query is required")
    query = query.strip()
    QUERY_CHECKS[search_field](query)

    return {"request_id": request_id.strip(), "search_field": search_field, "query": query}


def get_caller_id(event):
    """The caller's user_id, from the API Gateway authorizer or a header."""
    caller = None
    if isinstance(event, dict):
        authorizer = (event.get("requestContext") or {}).get("authorizer") or {}
        claims = authorizer.get("claims") or authorizer
        headers = event.get("headers") or {}
        caller = (
            claims.get("custom:user_id")
            or claims.get("user_id")
            or headers.get("X-User-Id")
            or headers.get("x-user-id")
            or event.get("user_id")
        )
    if not isinstance(caller, str) or not caller.strip():
        raise UnauthorizedError("Missing or invalid caller")
    return caller.strip()


def clean(value):
    """Missing values become None, never NaN or an empty string."""
    if value is None or pd.isna(value):
        return None
    text = str(value).strip()
    return text or None


def find_request(requests, request_id):
    """The one row for this request, or a 400 if it doesn't exist."""
    rows = requests[requests["req_id"].fillna("").str.strip() == request_id]
    if rows.empty:
        raise BadRequestError("request_id does not exist")
    return rows.iloc[0]


def check_lead_volunteer(request_row, caller_id):
    """Only the lead volunteer can search (also a 403 when the request has no lead)."""
    if clean(request_row["lead_volunteer_id"]) != caller_id:
        raise ForbiddenError("Only the lead volunteer for this request can search for volunteers")


# ---------- data loading (the only place that reads files) ----------

def read_mock_csv(table):
    """Read one table as plain text, keeping only the columns this API needs."""
    filenames, columns = TABLES[table]
    for filename in filenames:
        path = os.path.join(MOCK_DATA_DIR, filename)
        if os.path.exists(path):
            header = pd.read_csv(path, nrows=0).columns
            missing = [col for col in columns if col not in header]
            if missing:
                raise DataSourceError(f"{filename} is missing column(s): {', '.join(missing)}")
            return pd.read_csv(path, dtype=str, usecols=list(columns))
    raise DataSourceError(f"{filenames[0]} not found in mock_data folder")


def load_tables():
    return {table: read_mock_csv(table) for table in TABLES}


# ---------- who can appear in the results ----------

def eligible_people(tables, request_row, caller_id):
    """Active volunteers, without the caller and the request's beneficiary."""
    people = tables["users"]
    people = people[people["user_id"].isin(tables["volunteer_details"]["user_id"])]
    people = people[people["user_status_id"].fillna("").str.strip() == ACTIVE_STATUS]
    left_out = {caller_id, clean(request_row["beneficiary_id"])} - {None}
    return people[~people["user_id"].isin(left_out)]


# ---------- one step per search field ----------

def search_name(people, query):
    """Start of full_name, first_name or last_name, ignoring case."""
    text = query.strip().lower()
    starts = pd.Series(False, index=people.index)
    exact = pd.Series(False, index=people.index)
    for column in ("full_name", "first_name", "last_name"):
        names = people[column].fillna("").str.strip().str.lower()
        starts |= names.str.startswith(text)
        exact |= names == text
    found = people[starts].copy()
    found["is_exact"] = exact[starts]
    return found


def search_email(people, query):
    """Exact match on the email, ignoring case."""
    text = query.strip().lower()
    emails = people["primary_email_address"].fillna("").str.strip().str.lower()
    found = people[emails == text].copy()
    found["is_exact"] = True
    return found


def search_phone(people, query):
    """Digits only; the volunteer's digits must end with the query (last 10 digits at most)."""
    wanted = digits_only(query)
    tail = wanted[-PHONE_MATCH_DIGITS:]
    digits = people["primary_phone_number"].fillna("").map(digits_only)
    matches = digits.str.endswith(tail) & (digits != "")
    found = people[matches].copy()
    found["is_exact"] = digits[matches] == wanted
    return found


SEARCHES = {
    "name": search_name,
    "email": search_email,
    "phone": search_phone,
}


# ---------- building the response fields ----------

def is_placeholder_category(cat_id):
    """0.0.0.0 style ids (GENERAL_CATEGORY) are not a real cause."""
    return set(cat_id) <= {"0", "."}


def cat_order(cat_id):
    """3.3.2 -> (3, 3, 2), so the lowest id sorts first."""
    return tuple(int(part) if part.isdigit() else 0 for part in cat_id.split("."))


def pick_causes(user_ids, tables):
    """One skill name per volunteer: most recently updated, then lowest cat_id."""
    skills = tables["user_skills"]
    skills = skills[skills["user_id"].isin(user_ids)].copy()
    skills["cat_id"] = skills["cat_id"].fillna("").str.strip()
    skills = skills[(skills["cat_id"] != "") & ~skills["cat_id"].map(is_placeholder_category)]
    skills = skills.merge(tables["help_category"].assign(cat_id=lambda d: d["cat_id"].str.strip()),
                          on="cat_id", how="inner")
    updated = pd.to_datetime(skills["last_updated_at"], errors="coerce", utc=True, format="ISO8601")
    skills["updated"] = updated.map(lambda stamp: stamp.timestamp() if pd.notna(stamp) else 0)

    causes = {}
    for user_id, rows in skills.groupby("user_id"):
        best = min(rows.itertuples(), key=lambda row: (-row.updated, cat_order(row.cat_id)))
        causes[user_id] = clean(best.cat_name)
    return causes


def average_ratings(user_ids, tables):
    """Average stars per volunteer, 1 decimal. Values not in the mapping are ignored."""
    ratings = tables["volunteer_ratings"]
    ratings = ratings[ratings["user_id"].isin(user_ids)].copy()
    ratings["stars"] = ratings["rating"].fillna("").str.strip().str.upper().map(RATING_STARS)
    averages = ratings.dropna(subset=["stars"]).groupby("user_id")["stars"].mean()
    return {user_id: round(float(avg), 1) for user_id, avg in averages.items()}


def build_location(city, country_code):
    """City, Country code; just the code if the city is missing; None if both are."""
    parts = [part for part in (city, country_code) if part]
    return ", ".join(parts) if parts else None


def build_volunteers(found, tables, request_id):
    """Sort (exact first, then name) and turn the matches into response rows."""
    found = found.assign(sort_name=found["full_name"].fillna("").str.lower())
    found = found.sort_values(["is_exact", "sort_name", "user_id"], ascending=[False, True, True])

    user_ids = set(found["user_id"])
    assigned_rows = tables["volunteers_assigned"]
    assigned = set(assigned_rows.loc[assigned_rows["req_id"].fillna("").str.strip() == request_id,
                                     "volunteer_id"])
    country_codes = dict(zip(tables["countries"]["country_id"], tables["countries"]["country_code"]))
    causes = pick_causes(user_ids, tables)
    ratings = average_ratings(user_ids, tables)

    volunteers = []
    for person in found.itertuples():
        volunteers.append({
            "volunteer_id": person.user_id,
            "name": clean(person.full_name),
            "cause": causes.get(person.user_id),
            "location": build_location(clean(person.city_name),
                                       clean(country_codes.get(person.country_id))),
            "rating": ratings.get(person.user_id),
            "phone": clean(person.primary_phone_number),
            "email": clean(person.primary_email_address),
            "already_assigned": person.user_id in assigned,
        })
    return volunteers


def find_volunteers(tables, request, request_row, caller_id):
    """Run the chosen search and build the 200 response body."""
    people = eligible_people(tables, request_row, caller_id)
    found = SEARCHES[request["search_field"]](people, request["query"])
    volunteers = build_volunteers(found, tables, request["request_id"])
    return {
        "request_id": request["request_id"],
        "search_field": request["search_field"],
        "query": request["query"],
        "total": len(volunteers),
        "volunteers": volunteers,
    }


def build_response(status_code, body):
    """Same response format as the other analytics lambdas."""
    return {"statusCode": status_code, "headers": HEADERS, "body": json.dumps(body)}


def lambda_handler(event, context):
    """Lambda entry point."""
    try:
        body = parse_event_body(event)
        request = validate_request(body)
        caller_id = get_caller_id(event)

        tables = load_tables()
        request_row = find_request(tables["requests"], request["request_id"])
        check_lead_volunteer(request_row, caller_id)

        return build_response(200, find_volunteers(tables, request, request_row, caller_id))
    except BadRequestError as exc:
        return build_response(400, {"error": str(exc)})
    except UnauthorizedError as exc:
        return build_response(401, {"error": str(exc)})
    except ForbiddenError as exc:
        return build_response(403, {"error": str(exc)})
    except DataSourceError as exc:
        logger.error("Volunteer search: %s", exc)
        return build_response(500, {"error": str(exc)})
    except Exception as exc:
        # only the error type is logged, so no search text or contact details leak
        logger.error("Volunteer search failed: %s", type(exc).__name__)
        return build_response(500, {"error": "Internal server error"})