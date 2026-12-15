import json
import math
import os
import re
import pandas as pd

try:
    import boto3
except ImportError:
    boto3 = None

try:
    import pg8000
except ImportError:
    pg8000 = None

try:
    from aws_lambda_powertools.utilities import parameters
except ImportError:
    parameters = None


GEN_AI_LAMBDA = "More_Org_GenAI_Py_v3126"

_lambda_client = None
_db_conn = None
_db_name = None


def get_lambda_client():
    global _lambda_client
    if boto3 is None:
        raise ImportError("boto3 is required to invoke the GenAI Lambda")
    if _lambda_client is None:
        _lambda_client = boto3.client("lambda")
    return _lambda_client


def get_db_connection():
    global _db_conn, _db_name
    if pg8000 is None or parameters is None:
        raise ImportError(
            "pg8000 and aws_lambda_powertools are required for live DB connections"
        )
    if _db_conn is not None:
        return _db_conn, _db_name

    param_path = os.getenv(
        "DB_SSM_PARAM_PATH",
        "/dev/saayam/db/Virginia/Analytics/user",
    )
    creds = json.loads(
        parameters.get_parameter(param_path, decrypt=True, max_age=3600)
    )
    _db_name = creds["DATABASE NAME"]
    _db_conn = pg8000.connect(
        host=creds["HOST"],
        user=creds["USERNAME"],
        password=creds["PASSWORD"],
        database=_db_name,
        port=creds["PORT"],
        ssl_context=True,
    )
    return _db_conn, _db_name


def parse_point_coords(raw_loc):
    """
    Parse coordinate strings like 'SRID=4326;POINT(-121.89 37.34)',
    'POINT(-121.89 37.34)', or '37.34, -121.89' into (lat, lon).
    Note: WKT POINT(lon lat) has longitude first and latitude second.
    """
    if not raw_loc or not isinstance(raw_loc, str):
        return None

    wkt_match = re.search(
        r"POINT\s*\(\s*([-+]?\d+(?:\.\d+)?)\s+([-+]?\d+(?:\.\d+)?)\s*\)",
        raw_loc.strip(),
        re.IGNORECASE,
    )
    if wkt_match:
        lon = float(wkt_match.group(1))
        lat = float(wkt_match.group(2))
        return (lat, lon)

    pair_match = re.fullmatch(
        r"\s*([-+]?\d+(?:\.\d+)?)\s*,\s*([-+]?\d+(?:\.\d+)?)\s*",
        raw_loc.strip(),
    )
    if pair_match:
        lat = float(pair_match.group(1))
        lon = float(pair_match.group(2))
        return (lat, lon)

    return None


def _haversine_km(lat1, lon1, lat2, lon2):
    r_km = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    )
    return 2 * r_km * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def find_nearest_city(lat, lon, cities_rows):
    """
    Given (lat, lon) and an iterable of city dicts/tuples with
    city_name, state_id, latitude (or lattitude), longitude,
    return the closest (city_name, state_id).
    """
    if lat is None or lon is None or not cities_rows:
        return None

    best_match = None
    best_dist = float("inf")

    for row in cities_rows:
        if isinstance(row, dict):
            city = row.get("city_name")
            state = row.get("state_id")
            c_lat = row.get("latitude", row.get("lattitude"))
            c_lon = row.get("longitude")
        else:
            city, state, c_lat, c_lon = row

        if not city or c_lat is None or c_lon is None:
            continue

        dist = _haversine_km(float(lat), float(lon), float(c_lat), float(c_lon))
        if dist < best_dist:
            best_dist = dist
            best_match = (str(city).strip(), str(state).strip() if state else None)

    return best_match


def format_city_location(city, state=None):
    city_clean = city.strip() if isinstance(city, str) and city.strip() else None
    state_clean = state.strip() if isinstance(state, str) and state.strip() else None

    if not city_clean and not state_clean:
        return None

    if city_clean and state_clean:
        display = f"{city_clean}, {state_clean}"
    else:
        display = city_clean or state_clean

    return {
        "city": city_clean,
        "state": state_clean,
        "display": display,
    }


def _parse_city_state_string(raw_str, cities_rows=None):
    """
    Convert a location string into city/state without returning street addresses.
    Supports 'City, ST' strings and coordinate strings via cities lookup.
    """
    if not raw_str or not isinstance(raw_str, str):
        return None

    cleaned = raw_str.strip()
    if not cleaned:
        return None

    coords = parse_point_coords(cleaned)
    if coords is not None:
        nearest = find_nearest_city(coords[0], coords[1], cities_rows or [])
        if nearest:
            return format_city_location(nearest[0], nearest[1])
        return None

    if "," in cleaned:
        parts = [p.strip() for p in cleaned.split(",") if p.strip()]
        if len(parts) >= 2:
            # Take city and state tokens only (never street lines)
            city_part = parts[-2] if len(parts) > 2 else parts[0]
            state_part = parts[-1]
            # Avoid treating a street number/name as a city if no state token exists
            if not re.fullmatch(r"\d+.*", city_part):
                return format_city_location(city_part, state_part)

    return format_city_location(cleaned, None)


def resolve_beneficiary_location(
    req_loc=None,
    user_curr_loc=None,
    profile_city=None,
    profile_state=None,
    cities_rows=None,
):
    """
    Resolve beneficiary location at city level in priority order:
      1. requests.req_loc
      2. user's current location
      3. user's profile address (city/state only; never street address)
    Returns dict {'city': ..., 'state': ..., 'display': ...} or None.
    """
    # 1. Request location
    resolved = _parse_city_state_string(req_loc, cities_rows=cities_rows)
    if resolved:
        return resolved

    # 2. User's current location
    resolved = _parse_city_state_string(user_curr_loc, cities_rows=cities_rows)
    if resolved:
        return resolved

    # 3. Profile address (city & state only; street lines intentionally excluded)
    if profile_city or profile_state:
        return format_city_location(profile_city, profile_state)

    return None


def _fetch_location_context_from_db(request_id=None, beneficiary_id=None):
    """
    Query requests, user_locations, users, and cities from PostgreSQL
    when request_id or beneficiary_id is provided.
    """
    conn, db_name = get_db_connection()
    cur = conn.cursor()
    try:
        req_loc = None
        resolved_beneficiary_id = beneficiary_id

        if request_id:
            cur.execute(
                f"SELECT req_loc, beneficiary_id FROM {db_name}.requests WHERE req_id = %s LIMIT 1",
                (request_id,),
            )
            row = cur.fetchone()
            if row:
                req_loc = row[0]
                if not resolved_beneficiary_id:
                    resolved_beneficiary_id = row[1]

        user_curr_loc = None
        profile_city = None
        profile_state = None

        if resolved_beneficiary_id:
            cur.execute(
                f"SELECT curr_loc FROM {db_name}.user_locations WHERE user_id = %s ORDER BY last_updated_at DESC LIMIT 1",
                (resolved_beneficiary_id,),
            )
            loc_row = cur.fetchone()
            if loc_row:
                user_curr_loc = loc_row[0]

            cur.execute(
                f"SELECT city_name, state_id FROM {db_name}.users WHERE user_id = %s LIMIT 1",
                (resolved_beneficiary_id,),
            )
            user_row = cur.fetchone()
            if user_row:
                profile_city = user_row[0]
                profile_state = user_row[1]

        cur.execute(
            f"SELECT city_name, state_id, lattitude, longitude FROM {db_name}.cities"
        )
        cities_rows = cur.fetchall()

        return {
            "req_loc": req_loc,
            "user_curr_loc": user_curr_loc,
            "profile_city": profile_city,
            "profile_state": profile_state,
            "cities_rows": cities_rows,
        }
    finally:
        cur.close()


def get_beneficiary_location(
    request_id=None,
    beneficiary_id=None,
    req_loc=None,
    user_curr_loc=None,
    profile_city=None,
    profile_state=None,
    cities_rows=None,
):
    """
    Resolve beneficiary location using explicit inputs if passed, or by querying
    the database when request_id / beneficiary_id is supplied.
    """
    if any(
        v is not None
        for v in (req_loc, user_curr_loc, profile_city, profile_state, cities_rows)
    ):
        return resolve_beneficiary_location(
            req_loc=req_loc,
            user_curr_loc=user_curr_loc,
            profile_city=profile_city,
            profile_state=profile_state,
            cities_rows=cities_rows,
        )

    if not request_id and not beneficiary_id:
        return None

    ctx = _fetch_location_context_from_db(
        request_id=request_id,
        beneficiary_id=beneficiary_id,
    )
    return resolve_beneficiary_location(
        req_loc=ctx["req_loc"],
        user_curr_loc=ctx["user_curr_loc"],
        profile_city=ctx["profile_city"],
        profile_state=ctx["profile_state"],
        cities_rows=ctx["cities_rows"],
    )


def get_orgs_from_db(location, category):
    try:
        conn, db_name = get_db_connection()
        df = pd.read_sql(
            f"SELECT * FROM {db_name}.organizations WHERE mission = '{category}' AND city_name = '{location}'",
            conn,
        )
        df["db_or_ai"] = "db"
        return df
    except Exception as e:
        raise Exception(f"Error fetching from DB: {str(e)}")


def get_ai_orgs(subject, description, location):
    try:
        client = get_lambda_client()
        response = client.invoke(
            FunctionName=GEN_AI_LAMBDA,
            InvocationType="RequestResponse",
            Payload=json.dumps({
                "subject": subject,
                "description": description,
                "location": location,
            }),
        )
        payload = json.loads(response["Payload"].read())
        if payload.get("statusCode") != 200:
            raise Exception(f"GenAI Lambda returned error: {payload}")
        orgs = pd.DataFrame(payload["body"]["organizations"])
        orgs["db_or_ai"] = "ai"
        return orgs
    except (KeyError, TypeError) as e:
        raise Exception(f"Unexpected response structure from GenAI Lambda: {str(e)}")
    except Exception as e:
        raise Exception(f"Error fetching AI orgs: {str(e)}")


def merge_organizations(db_organizations, genAI_organizations):
    try:
        db_organizations = db_organizations.rename(columns={
            "org_name": "name",
            "city_name": "location",
            "phone": "contact",
        })[["name", "location", "contact", "email", "web_url", "mission", "source", "db_or_ai"]]

        genAI_organizations = genAI_organizations.rename(columns={
            "organization_name": "name",
        })[["name", "location", "contact", "email", "web_url", "mission", "source", "db_or_ai"]]

        return pd.concat([db_organizations, genAI_organizations], ignore_index=True)
    except KeyError as e:
        raise Exception(f"Missing expected column during merge: {str(e)}")
    except Exception as e:
        raise Exception(f"Error merging organizations: {str(e)}")