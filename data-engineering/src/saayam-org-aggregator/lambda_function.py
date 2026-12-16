import json

from distance import (
    CityTableGeocoder,
    GeocodeSession,
    STATUS_ERROR,
    add_distances,
    beneficiary_city_label,
    build_geocoder,
    get_cache,
    resolve_beneficiary_point,
    sort_by_distance,
    without_distance,
)
from helpers import (
    get_req_info,
    get_ai_orgs,
    get_orgs_from_db,
    merge_organizations,
    get_beneficiary_location,
    get_beneficiary_location_candidates,
    load_city_coordinates,
    reset_db_connection,
)

# Built once per container so the cities lookup and coordinate cache are reused
# across warm invocations. Provider is chosen by GEOCODER_PROVIDER.
_GEOCODER = None
_CITIES = None


def _get_geocoder():
    """Share the city index between forward geocoding and the optional label."""
    global _GEOCODER, _CITIES
    if _GEOCODER is None:
        _CITIES = CityTableGeocoder(load_city_coordinates)
        _GEOCODER = build_geocoder({
            "cities_loader": load_city_coordinates,
            "city_table": _CITIES,
        })
    return _GEOCODER


def add_organization_distances(organizations, request_id, beneficiary_id, sort_by=None,
                               *, include_location=False):
    """Attach distances and optionally return the city of the same origin.

    Distance is measured from the beneficiary/request location only. Any
    distance failure leaves the list available with null distances. A city
    lookup failure only affects the optional beneficiary_location field.
    """
    beneficiary_point = None
    candidates = []
    try:
        geocoder = _get_geocoder()
        if include_location and geocoder is not _CITIES:
            # A custom distance provider may not initialize the city table.
            _CITIES.begin_request()
        session = GeocodeSession(geocoder)
        candidates = get_beneficiary_location_candidates(request_id, beneficiary_id)
        beneficiary_point, beneficiary_status = resolve_beneficiary_point(
            candidates, session
        )

        print(
            "distance origin:",
            beneficiary_point.source if beneficiary_point else None,
            beneficiary_status,
        )

        organizations = add_distances(
            organizations, beneficiary_point, beneficiary_status, session
        )

        cache = get_cache()
        print(
            "geocode cache hits/misses:", cache.hits, cache.misses,
            "external calls:", session.external_calls,
        )
    except Exception as e:  # noqa: BLE001
        print("distance calculation failed:", str(e))
        organizations = without_distance(organizations, STATUS_ERROR)

    if sort_by == "distance":
        organizations = sort_by_distance(organizations)

    print("organization count:", len(organizations))
    if not include_location:
        return organizations

    # A display lookup failure must never replace valid distances or change order.
    try:
        location = beneficiary_city_label(beneficiary_point, candidates, _CITIES)
    except Exception as exc:  # noqa: BLE001
        print("beneficiary city unavailable:", type(exc).__name__)
        location = None
    return {"beneficiary_location": location, "organizations": organizations}


def lambda_handler(event, context):
    """Return the legacy array unless the client explicitly requests city details."""
    try:
        raw_body = event.get("body")
        body = json.loads(raw_body) if isinstance(raw_body, str) else event

        request_id = body.get("request_id")
        beneficiary_id = body.get("beneficiary_id")

        print("request_id:", request_id)
        print("beneficiary_id:", beneficiary_id)

        if not request_id or not beneficiary_id:
            return {
                "statusCode": 400,
                "body": json.dumps(
                    {
                        "error": (
                            "Missing required fields: "
                            "request_id, beneficiary_id"
                        )
                    }
                ),
            }

        search_location, beneficiary_city = get_beneficiary_location(beneficiary_id)

        # Search scope for GenAI only. Distance never uses this default;
        # it comes from add_organization_distances below.
        if not search_location:
            search_location = "United States"

        if not beneficiary_city:
            beneficiary_city = ""

        req_info = get_req_info(request_id, beneficiary_id)

        subject = req_info.get("subject", "")
        description = req_info.get("description", "")
        category = req_info.get("category", "")

        if not category:
            return {
                "statusCode": 400,
                "body": json.dumps(
                    {
                        "error": (
                            f"Request {request_id} "
                            "has no category assigned"
                        )
                    }
                ),
            }

        db_organizations = get_orgs_from_db(
            beneficiary_city,
            category,
        )

        # A GenAI failure must not hide the database organizations.
        try:
            genai_organizations = get_ai_orgs(
                subject,
                description,
                search_location,
                category,
            )
        except Exception as e:  # noqa: BLE001
            print("GenAI organizations unavailable, continuing with DB results:", str(e))
            genai_organizations = None

        combined_list = merge_organizations(
            db_organizations,
            genai_organizations,
        )

        organizations = combined_list.to_dict(orient="records")

        result = add_organization_distances(
            organizations,
            request_id,
            beneficiary_id,
            sort_by=body.get("sort_by"),
            include_location=body.get("include_beneficiary_location") is True,
        )

        return {
            "statusCode": 200,
            "headers": {
                "Content-Type": "application/json",
                "Access-Control-Allow-Origin": "*",
            },
            "body": json.dumps(result),
        }

    except json.JSONDecodeError as e:
        return {
            "statusCode": 400,
            "body": json.dumps(
                {
                    "error": (
                        f"Invalid JSON in request body: {str(e)}"
                    )
                }
            ),
        }

    except Exception as e:
        print("saayam-org-aggregator error:", str(e))
        # Leave the shared DB connection usable for the next request.
        reset_db_connection()

        return {
            "statusCode": 500,
            "body": json.dumps(
                {
                    "error": (
                        f"Internal server error: {str(e)}"
                    )
                }
            ),
        }
