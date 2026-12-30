"""Find Volunteer Search API Lambda for Task #717."""

from __future__ import annotations

import json
import os
import re
from typing import Any

import psycopg2
from psycopg2.extras import RealDictCursor

CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,Authorization,X-User-Id",
    "Access-Control-Allow-Methods": "OPTIONS,POST",
    "Content-Type": "application/json",
}

VALID_SEARCH_FIELDS = ("name", "email", "phone")
MIN_NAME_LENGTH = 3
MIN_PHONE_DIGITS = 7
PHONE_MATCH_DIGITS = 10
EXCLUDED_CAT_ID = "0.0.0.0"

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
RATING_MAP = {
    "POOR": 1.0,
    "BELOW_AVERAGE": 2.0,
    "AVERAGE": 3.0,
    "GOOD": 4.0,
    "EXCELLENT": 5.0,
}


def _json_response(status_code: int, payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": CORS_HEADERS,
        "body": json.dumps(payload),
    }


def _parse_body(event: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    raw_body = event.get("body")
    if raw_body is None:
        return None, "Request body is required"

    if isinstance(raw_body, dict):
        payload = raw_body
    elif isinstance(raw_body, str):
        stripped = raw_body.strip()
        if not stripped:
            return None, "Request body is required"
        try:
            payload = json.loads(stripped)
        except json.JSONDecodeError:
            return None, "Invalid JSON body"
    else:
        return None, "Invalid request body"

    if not isinstance(payload, dict):
        return None, "Request body must be a JSON object"
    return payload, None


def _extract_caller_user_id(event: dict[str, Any], payload: dict[str, Any]) -> str | None:
    request_context = event.get("requestContext") or {}
    authorizer = request_context.get("authorizer") or {}

    claims = authorizer.get("claims")
    if isinstance(claims, dict):
        for key in ("sub", "user_id", "username", "cognito:username"):
            val = claims.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()

    jwt_claims = (authorizer.get("jwt") or {}).get("claims")
    if isinstance(jwt_claims, dict):
        for key in ("sub", "user_id", "username"):
            val = jwt_claims.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()

    for key in ("principalId", "user_id", "userId"):
        val = authorizer.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()

    headers = event.get("headers") or {}
    if isinstance(headers, dict):
        lower_headers = {str(k).lower(): v for k, v in headers.items()}
        for header_name in ("x-user-id", "x-caller-user-id"):
            val = lower_headers.get(header_name)
            if isinstance(val, str) and val.strip():
                return val.strip()

    caller_val = payload.get("caller_user_id")
    if isinstance(caller_val, str) and caller_val.strip():
        return caller_val.strip()

    return None


def _digits_only(value: str | None) -> str:
    if not value:
        return ""
    return "".join(ch for ch in value if ch.isdigit())


def _normalize_optional_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text if text else None


def _format_location(city_name: Any, country_code: Any) -> str | None:
    city = _normalize_optional_text(city_name)
    country = _normalize_optional_text(country_code)
    if city and country:
        return f"{city}, {country}"
    if country:
        return country
    if city:
        return city
    return None


def _compute_rating(raw_ratings: list[Any]) -> float | None:
    scores: list[float] = []
    for item in raw_ratings:
        if item is None:
            continue
        key = str(item).strip().upper()
        if key in RATING_MAP:
            scores.append(RATING_MAP[key])
    if not scores:
        return None
    return round(sum(scores) / len(scores), 1)


def _get_db_connection():
    dsn = os.environ.get("DATABASE_URL") or os.environ.get("DB_DSN")
    if dsn:
        return psycopg2.connect(dsn, cursor_factory=RealDictCursor)

    host = os.environ.get("DB_HOST")
    dbname = os.environ.get("DB_NAME")
    user = os.environ.get("DB_USER")
    password = os.environ.get("DB_PASSWORD")
    port = int(os.environ.get("DB_PORT", "5432"))

    if not all([host, dbname, user, password]):
        raise RuntimeError("Database configuration is missing")

    return psycopg2.connect(
        host=host,
        dbname=dbname,
        user=user,
        password=password,
        port=port,
        cursor_factory=RealDictCursor,
    )


def _load_request_context(conn, request_id: str) -> dict[str, Any] | None:
    sql = """
        SELECT req_id, lead_volunteer_id, beneficiary_id
        FROM requests
        WHERE req_id = %s
        LIMIT 1
    """
    with conn.cursor() as cur:
        cur.execute(sql, (request_id,))
        row = cur.fetchone()
    return dict(row) if row else None


def _load_candidate_volunteers(conn, exclude_ids: set[str]) -> list[dict[str, Any]]:
    sql = """
        SELECT
            u.user_id,
            u.full_name,
            u.first_name,
            u.last_name,
            u.primary_email_address,
            u.primary_phone_number,
            u.city_name,
            c.country_code
        FROM volunteer_details vd
        INNER JOIN users u
            ON u.user_id = vd.user_id
        LEFT JOIN countries c
            ON c.country_id = u.country_id
        WHERE u.user_status_id = 1
    """
    with conn.cursor() as cur:
        cur.execute(sql)
        rows = cur.fetchall()

    candidates: list[dict[str, Any]] = []
    for row in rows:
        uid = _normalize_optional_text(row.get("user_id"))
        if not uid or uid in exclude_ids:
            continue
        candidates.append(dict(row))
    return candidates


def _load_assigned_volunteer_ids(conn, request_id: str) -> set[str]:
    sql = """
        SELECT volunteer_id
        FROM volunteers_assigned
        WHERE req_id = %s
    """
    with conn.cursor() as cur:
        cur.execute(sql, (request_id,))
        rows = cur.fetchall()

    assigned: set[str] = set()
    for row in rows:
        vid = _normalize_optional_text(row.get("volunteer_id"))
        if vid:
            assigned.add(vid)
    return assigned


def _load_volunteer_causes(conn, volunteer_ids: list[str]) -> dict[str, str]:
    if not volunteer_ids:
        return {}

    sql = """
        SELECT
            us.user_id,
            us.cat_id::text AS cat_id,
            us.last_updated_at,
            hc.cat_name
        FROM user_skills us
        INNER JOIN help_category hc
            ON hc.cat_id::text = us.cat_id::text
        WHERE us.user_id = ANY(%s)
          AND us.cat_id::text <> %s
    """
    with conn.cursor() as cur:
        cur.execute(sql, (volunteer_ids, EXCLUDED_CAT_ID))
        rows = cur.fetchall()

    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        uid = _normalize_optional_text(row.get("user_id"))
        cat_name = _normalize_optional_text(row.get("cat_name"))
        cat_id = _normalize_optional_text(row.get("cat_id")) or ""
        if not uid or not cat_name or cat_id == EXCLUDED_CAT_ID:
            continue
        grouped.setdefault(uid, []).append(
            {
                "cat_id": cat_id,
                "cat_name": cat_name,
                "last_updated_at": row.get("last_updated_at"),
            }
        )

    causes: dict[str, str] = {}
    for uid, items in grouped.items():
        items.sort(
            key=lambda x: (
                x["last_updated_at"] is None,
                -(x["last_updated_at"].timestamp())
                if hasattr(x["last_updated_at"], "timestamp")
                else 0.0,
                str(x["last_updated_at"] or ""),
                x["cat_id"],
            )
        )
        # Sort deterministically: latest timestamp first, then lowest cat_id.
        items_sorted = sorted(
            items,
            key=lambda x: (
                x["last_updated_at"] is None,
                x["last_updated_at"],
            ),
            reverse=True,
        )
        # Group ties on last_updated_at and pick lowest cat_id.
        top_ts = items_sorted[0]["last_updated_at"]
        tied = [x for x in items_sorted if x["last_updated_at"] == top_ts]
        tied.sort(key=lambda x: x["cat_id"])
        causes[uid] = tied[0]["cat_name"]

    return causes


def _load_volunteer_ratings(conn, volunteer_ids: list[str]) -> dict[str, float]:
    if not volunteer_ids:
        return {}

    sql = """
        SELECT user_id, rating
        FROM volunteer_ratings
        WHERE user_id = ANY(%s)
    """
    with conn.cursor() as cur:
        cur.execute(sql, (volunteer_ids,))
        rows = cur.fetchall()

    grouped: dict[str, list[Any]] = {}
    for row in rows:
        uid = _normalize_optional_text(row.get("user_id"))
        if uid:
            grouped.setdefault(uid, []).append(row.get("rating"))

    ratings: dict[str, float] = {}
    for uid, raw_list in grouped.items():
        avg = _compute_rating(raw_list)
        if avg is not None:
            ratings[uid] = avg
    return ratings


def _match_by_name(candidates: list[dict[str, Any]], query: str) -> list[tuple[dict[str, Any], bool]]:
    needle = query.strip().lower()
    matches: list[tuple[dict[str, Any], bool]] = []
    for row in candidates:
        full_name = (_normalize_optional_text(row.get("full_name")) or "").lower()
        first_name = (_normalize_optional_text(row.get("first_name")) or "").lower()
        last_name = (_normalize_optional_text(row.get("last_name")) or "").lower()

        starts_match = (
            full_name.startswith(needle)
            or first_name.startswith(needle)
            or last_name.startswith(needle)
        )
        if starts_match:
            exact = full_name == needle
            matches.append((row, exact))
    return matches


def _match_by_email(candidates: list[dict[str, Any]], query: str) -> list[tuple[dict[str, Any], bool]]:
    needle = query.strip().lower()
    matches: list[tuple[dict[str, Any], bool]] = []
    for row in candidates:
        email = (_normalize_optional_text(row.get("primary_email_address")) or "").lower()
        if email and email == needle:
            matches.append((row, True))
    return matches


def _match_by_phone(candidates: list[dict[str, Any]], query: str) -> list[tuple[dict[str, Any], bool]]:
    query_digits = _digits_only(query)
    needle = query_digits[-PHONE_MATCH_DIGITS:]
    matches: list[tuple[dict[str, Any], bool]] = []
    for row in candidates:
        stored_digits = _digits_only(_normalize_optional_text(row.get("primary_phone_number")))
        if not stored_digits:
            continue
        stored_tail = stored_digits[-PHONE_MATCH_DIGITS:]
        if stored_digits.endswith(needle) or stored_tail == needle:
            exact = stored_digits == query_digits
            matches.append((row, exact))
    return matches


def _search_candidates(
    candidates: list[dict[str, Any]],
    search_field: str,
    query: str,
) -> list[tuple[dict[str, Any], bool]]:
    if search_field == "name":
        return _match_by_name(candidates, query)
    if search_field == "email":
        return _match_by_email(candidates, query)
    if search_field == "phone":
        return _match_by_phone(candidates, query)
    return []


def _validate_request(payload: dict[str, Any]) -> tuple[str | None, str | None, str | None, str | None]:
    request_id = _normalize_optional_text(payload.get("request_id"))
    if not request_id:
        return None, None, None, "request_id is required"

    search_field_raw = payload.get("search_field")
    search_field = search_field_raw.strip().lower() if isinstance(search_field_raw, str) else ""
    if search_field not in VALID_SEARCH_FIELDS:
        return None, None, None, "search_field must be one of: name, email, phone"

    query_raw = payload.get("query")
    if not isinstance(query_raw, str):
        return None, None, None, "query is required"
    query = query_raw.strip()

    if search_field == "name":
        if len(query) < MIN_NAME_LENGTH:
            return None, None, None, "query must be at least 3 characters for name search"
    elif search_field == "email":
        if not query or not EMAIL_PATTERN.match(query):
            return None, None, None, "query must be a valid email address"
    elif search_field == "phone":
        digits = _digits_only(query)
        if len(digits) < MIN_PHONE_DIGITS:
            return None, None, None, "query must contain at least 7 digits for phone search"

    return request_id, search_field, query, None


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    event = event or {}

    if event.get("httpMethod") == "OPTIONS":
        return _json_response(200, {"ok": True})

    payload, body_error = _parse_body(event)
    if body_error or payload is None:
        return _json_response(400, {"error": body_error or "Request body is required"})

    caller_user_id = _extract_caller_user_id(event, payload)
    if not caller_user_id:
        return _json_response(401, {"error": "Missing or invalid caller identity"})

    request_id, search_field, query, validation_error = _validate_request(payload)
    if validation_error or request_id is None or search_field is None or query is None:
        return _json_response(400, {"error": validation_error or "Invalid request"})

    try:
        conn = _get_db_connection()
    except Exception:
        return _json_response(500, {"error": "Database connection failed"})

    try:
        req_row = _load_request_context(conn, request_id)
        if not req_row:
            return _json_response(400, {"error": "Request not found"})

        lead_volunteer_id = _normalize_optional_text(req_row.get("lead_volunteer_id"))
        if not lead_volunteer_id or caller_user_id != lead_volunteer_id:
            return _json_response(
                403,
                {"error": "Only the lead volunteer for this request can search for volunteers"},
            )

        exclude_ids = {lead_volunteer_id}
        beneficiary_id = _normalize_optional_text(req_row.get("beneficiary_id"))
        if beneficiary_id:
            exclude_ids.add(beneficiary_id)

        candidates = _load_candidate_volunteers(conn, exclude_ids)
        assigned_ids = _load_assigned_volunteer_ids(conn, request_id)

        matched = _search_candidates(candidates, search_field, query)
        matched.sort(
            key=lambda item: (
                not item[1],
                (_normalize_optional_text(item[0].get("full_name")) or "").lower(),
                _normalize_optional_text(item[0].get("user_id")) or "",
            )
        )

        matched_ids = [
            uid
            for row, _ in matched
            if (uid := _normalize_optional_text(row.get("user_id"))) is not None
        ]
        causes_by_id = _load_volunteer_causes(conn, matched_ids)
        ratings_by_id = _load_volunteer_ratings(conn, matched_ids)

        volunteers: list[dict[str, Any]] = []
        for row, _ in matched:
            uid = _normalize_optional_text(row.get("user_id"))
            if not uid:
                continue
            volunteers.append(
                {
                    "volunteer_id": uid,
                    "name": _normalize_optional_text(row.get("full_name")),
                    "cause": causes_by_id.get(uid),
                    "location": _format_location(row.get("city_name"), row.get("country_code")),
                    "rating": ratings_by_id.get(uid),
                    "phone": _normalize_optional_text(row.get("primary_phone_number")),
                    "email": _normalize_optional_text(row.get("primary_email_address")),
                    "already_assigned": uid in assigned_ids,
                }
            )

        return _json_response(
            200,
            {
                "request_id": request_id,
                "search_field": search_field,
                "query": query,
                "total": len(volunteers),
                "volunteers": volunteers,
            },
        )
    except Exception:
        return _json_response(500, {"error": "Internal server error"})
    finally:
        conn.close()