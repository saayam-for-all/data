import boto3
import json
import logging
import os
import socket
import urllib.error
import urllib.request

from aws_lambda_powertools.utilities import parameters
import pandas as pd
import psycopg2

from distance import (
    GEO_ADDRESS,
    GEO_CITY,
    GEO_STATE,
    LocationCandidate,
    is_blank,
)

logger = logging.getLogger(__name__)

# GenAI organization search. By default we call GenAI's API, the same way the
# web app does, so GenAI can rename or rebuild its Lambda functions without us
# changing anything. GENAI_MODE=invoke switches back to the old direct Lambda
# invoke (rollback only; set GENAI_LAMBDA_NAME if the function was renamed).
GENAI_MODE = os.environ.get("GENAI_MODE", "api").strip().lower()
GENAI_API_URL = os.environ.get(
    "GENAI_API_URL",
    "https://api.help-for-everyone.org/v1/genai/more_organizations_api",
)
# API Gateway gives up at 29 s; stop waiting first so we return a clean result.
GENAI_API_TIMEOUT_S = float(os.environ.get("GENAI_API_TIMEOUT_S", "25"))
GEN_AI_LAMBDA = os.environ.get("GENAI_LAMBDA_NAME", "More_Org_GenAI_Py_v3126")

_GENAI_HTTP_ERRORS = {
    401: "missing or expired user token",
    403: "token not allowed",
    429: "throttled",
    502: "GenAI side failed",
    504: "GenAI side timed out",
}

# Final response shape expected by the Request Details Organizations tab.
ORG_COLUMNS = [
    "name",
    "organization_type",
    "collaborator",
    "location",
    "size",
    "rating",
    "contact",
    "email",
    "web_url",
    "mission",
    "source",
]

# Internal geocoding inputs carried through the merge; distance.add_distances
# strips them before the response is returned.
GEO_COLUMNS = [GEO_ADDRESS, GEO_CITY, GEO_STATE]

# Address-like keys GenAI may return, most specific first.
AI_ADDRESS_KEYS = ("address", "full_address", "street_address", "location")

# Maps raw DB column names -> final response shape.
DB_RENAME = {
    "org_name": "name",
    "org_type": "organization_type",
    "is_collaborator": "collaborator",
    "org_rating": "rating",
    "org_size": "size",
    "web_url": "web_url",
    "phone": "contact",
}

# Maps raw GenAI payload column names -> final response shape.
AI_RENAME = {
    "organization_name": "name",
    "org_type": "organization_type",
    "is_collaborator": "collaborator",
    "contact": "contact",
    "web_url": "web_url",
}

# --- Cached at module level so Lambda cold-starts are cheap ---
lambda_client = boto3.client("lambda")

_creds = json.loads(
    parameters.get_parameter(
        "/dev/saayam/db/Virginia/Analytics/user",
        decrypt=True,
        max_age=3600,
    )
)
_db_name = _creds["DATABASE NAME"]


def _connect():
    """Open a new DB connection (re-reading the credentials, cached for 1 h)."""
    creds = json.loads(
        parameters.get_parameter(
            "/dev/saayam/db/Virginia/Analytics/user",
            decrypt=True,
            max_age=3600,
        )
    )
    conn = psycopg2.connect(
        host=creds["HOST"],
        user=creds["USERNAME"],
        password=creds["PASSWORD"],
        database=_db_name,
        port=creds["PORT"],
        sslmode="require",
        connect_timeout=5,
    )
    # This Lambda only reads. With autocommit each query finishes on its own, so the
    # connection never sits "idle in transaction" holding locks between requests
    # (which blocks ALTER TABLE etc.), and a failed query can't leave the connection
    # "aborted". The _rollback() calls below stay as an extra safety net.
    conn.autocommit = True
    return conn


_db_conn = _connect()


def ensure_db_connection():
    """Make sure the shared connection works before a request uses it (issue #620).

    The connection lives as long as the warm container. If the database restarted,
    failed over, or closed it for being idle, every query would fail until a cold
    start. A cheap "SELECT 1" finds that out; then we open a new connection.
    If reconnecting fails too, the error is raised and the request returns 500;
    the next request tries again.
    """
    global _db_conn
    if not _db_conn.closed:
        try:
            with _db_conn.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
            return
        except Exception as e:  # noqa: BLE001
            logger.warning("database connection lost, reconnecting: %s", e)
    try:
        _db_conn.close()
    except Exception:  # noqa: BLE001
        pass
    _db_conn = _connect()
    logger.warning("database reconnected")
# -------------------------------------------------------------


def _join_parts(parts, sep=", "):
    """Join values with `sep`, skipping None, NaN, and empty strings."""
    cleaned = [
        str(p).strip()
        for p in parts
        if p is not None
        and not (isinstance(p, float) and pd.isna(p))
        and str(p).strip()
    ]
    return sep.join(cleaned) if cleaned else None


def _empty_ai_frame():
    """Return an empty AI DataFrame with the final response columns."""
    return pd.DataFrame(columns=ORG_COLUMNS + GEO_COLUMNS)


def _rollback():
    """Clear an aborted transaction so later queries on the shared connection work.

    psycopg2 runs every query inside a transaction. After ONE failed query that
    transaction is "aborted" and Postgres rejects every later query on the same
    connection. The connection is cached at module level, so without a rollback a
    single failure would break every following request in this warm container.
    """
    try:
        _db_conn.rollback()
    except Exception:  # noqa: BLE001
        pass


def reset_db_connection():
    """Public wrapper so the handler can clear the connection after any failure."""
    _rollback()


def _query_all(sql, params):
    """Optional lookup: rows as a list of dicts, or None if the query failed.

    Used only for EXTRA data (names for geocoding). A failure is logged, rolled
    back and reported as None, so the caller can carry on without that data.
    """
    try:
        cursor = _db_conn.cursor()
        cursor.execute(sql, params)
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
    except Exception as e:  # noqa: BLE001 - optional lookup, never fatal
        logger.warning("optional lookup failed: %s", e)
        _rollback()
        return None


def get_state_country_names(state_ids):
    """{state_id: {"state_name", "country_name"}} for address building.

    Two separate queries, so losing read access to one table only loses that
    table's names. Missing names are simply left out of the address; the city
    and state code are still enough for the cities-table geocoder.
    """
    state_ids = sorted({str(s) for s in state_ids if not is_blank(s)})
    if not state_ids:
        return {}

    states = _query_all(
        f"""
        SELECT state_id, state_name, country_id
        FROM {_db_name}.states
        WHERE state_id = ANY(%s)
        """,
        (state_ids,),
    ) or []
    names = {
        str(r["state_id"]): {"state_name": r.get("state_name"), "country_name": None,
                             "country_id": r.get("country_id")}
        for r in states
    }

    country_ids = sorted({v["country_id"] for v in names.values()
                          if v["country_id"] is not None})
    if country_ids:
        countries = _query_all(
            f"""
            SELECT country_id, country_name
            FROM {_db_name}.countries
            WHERE country_id = ANY(%s)
            """,
            (country_ids,),
        ) or []
        by_id = {r["country_id"]: r.get("country_name") for r in countries}
        for value in names.values():
            value["country_name"] = by_id.get(value["country_id"])

    return names


def _query_one(sql, params):
    """Run a query; return (first row as a dict or None, failed). Never raises.

    `failed` lets callers tell "no such row" (a real answer) from "the query
    broke" (report as error, not as a missing location).
    """
    try:
        cursor = _db_conn.cursor()
        cursor.execute(sql, params)
        row = cursor.fetchone()
        if row is None:
            return None, False
        columns = [desc[0] for desc in cursor.description]
        return dict(zip(columns, row)), False
    except Exception as e:  # noqa: BLE001 - distance lookups must not break the API
        logger.warning("distance lookup query failed: %s", e)
        _rollback()
        return None, True


def _readable(value):
    """'UNITED_STATES' -> 'UNITED STATES'; blanks -> None."""
    return None if is_blank(value) else str(value).replace("_", " ").strip()


def _short_state(state_id):
    """'US-CA' -> 'CA', 'CA' -> 'CA'; longer ids/names -> None (use the name)."""
    if is_blank(state_id):
        return None
    value = str(state_id).strip()
    if "-" in value:
        value = value.split("-", 1)[1]
    return value if len(value) <= 3 else None


def get_beneficiary_location_candidates(request_id, beneficiary_id):
    """Ordered beneficiary/request location sources for distance (issue #433).

    1. requests.req_loc coordinates
    2. user_locations.curr_loc for the beneficiary
    3. beneficiary profile address (users; state/country names optional), geocoded
    4. requests.req_loc as free text (e.g. 'Suffolk, VA'), geocoded

    Uses the beneficiary only - never the volunteer/admin viewing the request,
    and never a default location such as 'United States'.
    """
    candidates = []

    request_row, failed = _query_one(
        f"""
        SELECT CAST(req_loc AS TEXT) AS req_loc
        FROM {_db_name}.requests
        WHERE req_id = %s
        """,
        (request_id,),
    )
    req_loc = request_row.get("req_loc") if request_row else None
    candidates.append(LocationCandidate("requests.req_loc", coordinates=req_loc,
                                        lookup_failed=failed))

    location_row, failed = _query_one(
        f"""
        SELECT CAST(curr_loc AS TEXT) AS curr_loc
        FROM {_db_name}.user_locations
        WHERE user_id = %s
        """,
        (beneficiary_id,),
    )
    if failed:
        candidates.append(LocationCandidate("user_locations.curr_loc", lookup_failed=True))
    elif location_row:
        candidates.append(
            LocationCandidate(
                "user_locations.curr_loc",
                coordinates=location_row.get("curr_loc"),
            )
        )

    profile, failed = _query_one(
        f"""
        SELECT addr_ln1, addr_ln2, addr_ln3, city_name, zip_code, state_id
        FROM {_db_name}.users
        WHERE user_id = %s
        """,
        (beneficiary_id,),
    )
    if failed:
        candidates.append(LocationCandidate("users.profile_address", lookup_failed=True))
    elif profile:
        names = get_state_country_names([profile.get("state_id")]).get(
            str(profile.get("state_id")), {}
        )
        profile["state_name"] = names.get("state_name")
        profile["country_name"] = names.get("country_name")
        address = _join_parts(
            [
                profile.get("addr_ln1"),
                profile.get("addr_ln2"),
                profile.get("addr_ln3"),
                profile.get("city_name"),
                _readable(profile.get("state_name")) or profile.get("state_id"),
                profile.get("zip_code"),
                _readable(profile.get("country_name")),
            ]
        )
        candidates.append(
            LocationCandidate(
                "users.profile_address",
                address=address,
                city=profile.get("city_name"),
                state=profile.get("state_id"),
                # City level only: this is shown to volunteers in the app.
                display=_join_parts(
                    [
                        profile.get("city_name"),
                        _short_state(profile.get("state_id"))
                        or _readable(profile.get("state_name")),
                    ]
                ) if not is_blank(profile.get("city_name")) else None,
            )
        )

    if not is_blank(req_loc):
        candidates.append(LocationCandidate("requests.req_loc_text", address=req_loc))

    return candidates


def load_city_coordinates():
    """Rows from cities for the city_table geocoder.

    Raises if cities cannot be read: the geocoder must be able to tell a failed
    read (temporary, retried later) from a genuinely empty table. Returning []
    on failure would be cached as "no cities" until the next cold start.

    state_code / state_name only add extra ways to match ("US-CA", "California");
    they come from a separate optional lookup so an unreadable states table
    doesn't take the city coordinates down with it.
    """
    try:
        df = pd.read_sql(
            f"""
            SELECT city_name, state_id, lattitude, longitude
            FROM {_db_name}.cities
            """,
            _db_conn,
        )
    except Exception:
        _rollback()
        raise

    rows = df.to_dict(orient="records")
    states = _query_all(
        f"SELECT state_id, state_code, state_name FROM {_db_name}.states", ()
    ) or []
    by_state = {str(r["state_id"]): r for r in states}
    for row in rows:
        extra = by_state.get(str(row.get("state_id")), {})
        row["state_code"] = extra.get("state_code")
        row["state_name"] = extra.get("state_name")
    return rows


def get_beneficiary_location(beneficiary_id):
    """Return beneficiary full location and city."""
    beneficiary_id_df = pd.read_sql(
        f"""
        SELECT *
        FROM {_db_name}.users
        WHERE user_id = %s
        """,
        _db_conn,
        params=(beneficiary_id,),
    )

    if beneficiary_id_df.empty:
        return None, None

    beneficiary_info = beneficiary_id_df.iloc[0]

    beneficiary_location_array = [
        beneficiary_info.get("addr_ln1"),
        beneficiary_info.get("addr_ln2"),
        beneficiary_info.get("addr_ln3"),
        beneficiary_info.get("city_name"),
        beneficiary_info.get("zip_code"),
    ]

    beneficiary_location = _join_parts(beneficiary_location_array)
    beneficiary_city = beneficiary_info.get("city_name")

    return beneficiary_location, beneficiary_city


def get_req_info(request_id, beneficiary_id):
    """Look up one request and return category, description, and subject."""
    try:
        cursor = _db_conn.cursor()

        cursor.execute(
            f"""
            SELECT *
            FROM {_db_name}.requests
            WHERE req_id = %s
              AND beneficiary_id = %s
            """,
            (request_id, beneficiary_id),
        )

        row = cursor.fetchone()

        if row is None:
            raise Exception(
                f"No request found with req_id={request_id} "
                f"and beneficiary_id={beneficiary_id}"
            )

        columns = [desc[0] for desc in cursor.description]
        request_info = dict(zip(columns, row))

        cat_id = request_info.get("req_cat_id")
        if cat_id is None:
            raise Exception(f"Request {request_id} has no category assigned")

        cursor.execute(
            f"""
            SELECT *
            FROM {_db_name}.help_categories
            WHERE cat_id = %s
            """,
            (cat_id,),
        )

        row = cursor.fetchone()

        if row is None:
            raise Exception(f"No category found with cat_id={cat_id}")

        columns = [desc[0] for desc in cursor.description]
        category = dict(zip(columns, row))

        return {
            "category": category.get("cat_name"),
            "description": request_info.get("req_desc"),
            "subject": request_info.get("req_subj"),
        }

    except psycopg2.DatabaseError as e:
        _rollback()
        raise Exception(
            f"Database error while fetching request {request_id}: {e}"
        ) from e


def get_user_info(user_ids):
    """Return representative contact information for supplied user IDs."""
    user_info = []

    for user_id in user_ids:
        if user_id is None:
            continue

        user_id_df = pd.read_sql(
            f"""
            SELECT *
            FROM {_db_name}.users
            WHERE user_id = %s
            """,
            _db_conn,
            params=(user_id,),
        )

        if user_id_df.empty:
            continue

        row = user_id_df.iloc[0]

        person_name = _join_parts(
            [row.get("first_name"), row.get("last_name")],
            sep=" ",
        )

        location = _join_parts(
            [
                row.get("addr_ln1"),
                row.get("addr_ln2"),
                row.get("addr_ln3"),
                row.get("city_name"),
                row.get("zip_code"),
            ]
        )

        user_info.append(
            {
                "PersonName": person_name,
                "Phone": row.get("primary_phone_number"),
                "Email": row.get("primary_email_address"),
                "Location": location,
            }
        )

    return user_info


def get_representatives_for_orgs(df):
    """Attach representatives to non-collaborator organizations."""
    reps_per_org = []

    for _, row in df.iterrows():
        if row.get("is_collaborator"):
            reps_per_org.append(None)
            continue

        org_id = row.get("org_id")
        if org_id is None:
            reps_per_org.append(None)
            continue

        try:
            user_id_df = pd.read_sql(
                f"""
                SELECT uo.user_id
                FROM {_db_name}.organizations AS o
                LEFT JOIN {_db_name}.user_org_map AS uo
                    ON uo.org_id = o.org_id
                WHERE o.org_id = %s
                """,
                _db_conn,
                params=(org_id,),
            )

            user_ids = user_id_df["user_id"].dropna().tolist()
            reps_per_org.append(get_user_info(user_ids))

        except Exception as e:  # noqa: BLE001 - one org's reps must not fail the list
            _rollback()
            logger.warning(
                "Failed to fetch reps for org %s: %s",
                org_id,
                e,
            )
            reps_per_org.append(None)

    df["Representatives"] = reps_per_org
    return df


def get_orgs_from_db(location, category):
    """Find DB organizations by category and, when available, city.

    Category matching uses org_skills -> help_categories rather than comparing
    the free-text organizations.mission field to a category label.
    """
    if not category:
        raise Exception(
            f"get_orgs_from_db requires category (got category={category!r})"
        )

    try:
        if location:
            city = (
                location.split(",")[0].strip()
                if "," in location
                else location.strip()
            )

            df = pd.read_sql(
                f"""
                SELECT DISTINCT o.*
                FROM {_db_name}.organizations AS o
                INNER JOIN {_db_name}.org_skills AS os
                    ON o.org_id = os.org_id
                INNER JOIN {_db_name}.help_categories AS hc
                    ON os.cat_id = hc.cat_id
                WHERE hc.cat_name = %s
                  AND o.city_name = %s
                """,
                _db_conn,
                params=(category, city),
            )
        else:
            df = pd.read_sql(
                f"""
                SELECT DISTINCT o.*
                FROM {_db_name}.organizations AS o
                INNER JOIN {_db_name}.org_skills AS os
                    ON o.org_id = os.org_id
                INNER JOIN {_db_name}.help_categories AS hc
                    ON os.cat_id = hc.cat_id
                WHERE hc.cat_name = %s
                """,
                _db_conn,
                params=(category,),
            )

        df["source"] = "db"

        df["location"] = df.apply(
            lambda r: _join_parts(
                [r.get("city_name"), r.get("state_id")]
            ),
            axis=1,
        )

        df = get_representatives_for_orgs(df)

    except Exception as e:  # noqa: BLE001
        _rollback()
        raise Exception(
            f"Database error while fetching orgs "
            f"for {location}/{category}: {e}"
        ) from e

    # Distance-only enrichment runs AFTER the essential query has succeeded,
    # and can never fail the organizations list.
    try:
        add_db_geo_columns(df)
    except Exception as e:  # noqa: BLE001
        logger.warning("could not build organization addresses: %s", e)
        for column in GEO_COLUMNS:
            df[column] = None
    return df


def add_db_geo_columns(df):
    """Full address (real names, not IDs) used to geocode DB organizations."""
    if df.empty:
        for column in GEO_COLUMNS:
            df[column] = None
        return df

    names = get_state_country_names(df.get("state_id", pd.Series(dtype=object)).tolist())

    def _address(r):
        state_names = names.get(str(r.get("state_id")), {})
        return _join_parts(
            [
                r.get("street"),
                r.get("city_name"),
                _readable(state_names.get("state_name")) or r.get("state_id"),
                r.get("zip_code"),
                _readable(state_names.get("country_name")),
            ]
        )

    df[GEO_ADDRESS] = df.apply(_address, axis=1)
    df[GEO_CITY] = df.get("city_name")
    df[GEO_STATE] = df.get("state_id")
    return df


def add_ai_geo_columns(df):
    """Use the real address/location GenAI returned; None when it has none."""
    def _address(row):
        for key in AI_ADDRESS_KEYS:
            value = row.get(key)
            if not is_blank(value):
                return str(value).strip()
        return None

    df[GEO_ADDRESS] = df.apply(_address, axis=1) if not df.empty else None
    df[GEO_CITY] = None
    df[GEO_STATE] = None
    return df


def get_authorization_header(event):
    """The logged-in user's token from the incoming API Gateway event.

    Header names are case-insensitive ("Authorization" or "authorization").
    Proxy integrations put headers in event["headers"]; the default non-proxy
    mapping template puts them in event["params"]["header"]. Returns None if
    there is no token. The token is passed on unchanged and never logged.
    """
    if not isinstance(event, dict):
        return None
    sources = [event.get("headers")]
    params = event.get("params")
    if isinstance(params, dict):
        sources.append(params.get("header"))
    for headers in sources:
        if not isinstance(headers, dict):
            continue
        for name, value in headers.items():
            if str(name).lower() == "authorization" and value:
                return value
    return None


def _call_genai_api(request_payload, auth_header):
    """POST to GenAI's more_organizations API and return the parsed JSON."""
    if not auth_header:
        # GenAI checks the same Cognito user pool as we do; without the user's
        # token it would only answer 401, so don't wait for that.
        raise Exception("GenAI API not called: no Authorization header on the request")

    request = urllib.request.Request(
        GENAI_API_URL,
        data=json.dumps(request_payload).encode("utf-8"),
        method="POST",
        headers={"Content-Type": "application/json", "Authorization": auth_header},
    )
    try:
        with urllib.request.urlopen(request, timeout=GENAI_API_TIMEOUT_S) as response:
            raw = response.read()
            status = response.status
    except urllib.error.HTTPError as e:
        reason = _GENAI_HTTP_ERRORS.get(e.code, "unexpected status")
        raise Exception(f"GenAI API returned HTTP {e.code} ({reason})") from e
    except (socket.timeout, TimeoutError) as e:
        raise Exception(f"GenAI API timed out after {GENAI_API_TIMEOUT_S:g} s") from e
    except urllib.error.URLError as e:
        if isinstance(getattr(e, "reason", None), (socket.timeout, TimeoutError)):
            raise Exception(f"GenAI API timed out after {GENAI_API_TIMEOUT_S:g} s") from e
        raise Exception(f"GenAI API call failed: {e.reason}") from e

    if status != 200:
        reason = _GENAI_HTTP_ERRORS.get(status, "unexpected status")
        raise Exception(f"GenAI API returned HTTP {status} ({reason})")
    return json.loads(raw)


def _invoke_genai_lambda(request_payload):
    """Old path: invoke the GenAI Lambda directly (rollback only)."""
    try:
        response = lambda_client.invoke(
            FunctionName=GEN_AI_LAMBDA,
            InvocationType="RequestResponse",
            Payload=json.dumps(request_payload),
        )
    except boto3.exceptions.Boto3Error as e:
        raise Exception(f"Failed to invoke GenAI Lambda: {e}") from e
    return json.loads(response["Payload"].read())


def get_ai_orgs(subject, description, location, category, auth_header=None):
    """Ask GenAI for additional organizations.

    Calls GenAI's API with the user's token (default), or the GenAI Lambda
    directly when GENAI_MODE=invoke. The request and response JSON are the
    same either way, so the parsing below is shared.
    """
    request_payload = {
        "subject": subject,
        "description": description,
        "location": location,
        "category": category,
    }
    try:
        if GENAI_MODE == "invoke":
            payload = _invoke_genai_lambda(request_payload)
        else:
            payload = _call_genai_api(request_payload, auth_header)

        if isinstance(payload, str):
            payload = json.loads(payload)
        # Normally {"statusCode": 200, "body": {"organizations": [...]}}; accept
        # a bare {"organizations": [...]} too.
        if "statusCode" not in payload and "organizations" in payload:
            payload = {"statusCode": 200, "body": payload}

        status_code = payload.get("statusCode")

        body = payload.get("body", {})
        if isinstance(body, str):
            try:
                body = json.loads(body)
            except json.JSONDecodeError:
                body = {}

        # Graceful degradation: keep DB results if GenAI is unavailable.
        if status_code == 502 and body.get("code") == "ORG_SEARCH_UNAVAILABLE":
            logger.warning(
                "GenAI organization search unavailable; continuing with DB results"
            )
            return _empty_ai_frame()

        if status_code != 200:
            raise Exception(f"GenAI returned error status {status_code}: {body}")

        org_records = body.get("organizations", [])

        # Empty AI results are valid and should not fail the merge.
        if not org_records:
            return _empty_ai_frame()

        orgs = pd.DataFrame(org_records)
        orgs["source"] = "ai"
        orgs["is_collaborator"] = False

        return add_ai_geo_columns(orgs)

    except (KeyError, TypeError, AttributeError, json.JSONDecodeError) as e:
        raise Exception(f"Unexpected response structure from GenAI: {e}") from e


def merge_organizations(db_organizations, genAI_organizations):
    """Normalize DB and AI organizations and combine them safely."""

    def _normalize(df, rename_map):
        if df is None or df.empty:
            return pd.DataFrame(columns=ORG_COLUMNS + GEO_COLUMNS)

        normalized = df.rename(columns=rename_map).copy()

        # GEO_COLUMNS are internal and removed again after distance calculation.
        return normalized.reindex(columns=ORG_COLUMNS + GEO_COLUMNS)

    try:
        db_orgs = _normalize(db_organizations, DB_RENAME)
        ai_orgs = _normalize(genAI_organizations, AI_RENAME)

        return pd.concat(
            [db_orgs, ai_orgs],
            ignore_index=True,
        )

    except Exception as e:
        raise Exception(
            f"Failed to merge organization results: {e}"
        ) from e
