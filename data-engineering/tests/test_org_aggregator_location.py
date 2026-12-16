"""Local handler tests for #765. Only database and service helpers are stubbed."""

import importlib
import json
import sys
from pathlib import Path
from unittest.mock import Mock, patch

import pytest


LAMBDA_DIR = Path(__file__).resolve().parents[1] / "src" / "saayam-org-aggregator"
IDS = {"request_id": "REQ-SAMPLE-765", "beneficiary_id": "DEMO-USER-765"}
OPT_IN = {**IDS, "include_beneficiary_location": True}
REQUEST = "requests.req_loc"
CURRENT = "user_locations.curr_loc"
PROFILE = "users.profile_address"
SAN_JOSE = {"city": "San Jose", "state": "CA", "display": "San Jose, CA"}
CITIES = [
    dict(city_name="San Francisco", state_id="CA", lattitude=37.77, longitude=-122.42),
    dict(city_name="San Jose", state_id="233.7", state_code="US-CA",
         lattitude=37.34, longitude=-121.89),
    dict(city_name="Chicago", state_id="IL", lattitude=41.88, longitude=-87.63),
]


@pytest.fixture
def aggregator(monkeypatch):
    """Import isolated Lambda modules without initializing a live DB or AWS client."""
    monkeypatch.syspath_prepend(str(LAMBDA_DIR))
    monkeypatch.setenv("GEOCODER_PROVIDER", "city_table")
    helpers = Mock()
    helpers.get_beneficiary_location.return_value = ("12 Private St, Chicago, 60601", "Chicago")
    helpers.get_req_info.return_value = {"category": "Food", "description": "12 Private St"}
    helpers.load_city_coordinates.return_value = CITIES
    helpers.merge_organizations.return_value.to_dict.return_value = [
        {"name": "Online", "location": "online"},
        {"name": "Lake Pantry", "location": "Chicago, IL"},
        {"name": "Bay Pantry", "_geo_address": "San Jose, CA"},
    ]
    with patch.dict(sys.modules, helpers=helpers):
        # The Lambda directory contains hyphens and uses top-level imports.
        sys.modules.pop("distance", None)
        sys.modules.pop("lambda_function", None)
        distance = importlib.import_module("distance")
        handler = importlib.import_module("lambda_function")
    return handler, helpers, distance.LocationCandidate


def invoke(handler, event=OPT_IN):
    """Run the real handler and decode its API Gateway response."""
    response = handler.lambda_handler(event, None)
    assert response["statusCode"] == 200
    return json.loads(response["body"])


def test_request_wins_and_preserves_sorted_list(aggregator, capsys):
    handler, helpers, candidate = aggregator
    helpers.get_beneficiary_location_candidates.return_value = [
        candidate(REQUEST, coordinates="SRID=4326;POINT(-121.89 37.34)"),
        candidate(CURRENT, coordinates="POINT(-87.63 41.88)"),
        candidate(PROFILE, address="12 Private St, Chicago, IL", city="Chicago", state="IL"),
    ]
    original = invoke(handler, {**IDS, "sort_by": "distance"})
    result = invoke(handler, {"body": json.dumps({**OPT_IN, "sort_by": "distance"})})
    assert result == {"beneficiary_location": SAN_JOSE, "organizations": original}
    assert [org["name"] for org in original] == ["Bay Pantry", "Lake Pantry", "Online"]
    assert original[0]["distance"] == 0.0
    assert original[-1]["distance_status"] == "online"
    assert "_geo_address" not in original[0]
    assert "12 Private St" not in json.dumps(result) + capsys.readouterr().out
    helpers.load_city_coordinates.assert_called_once_with()
    assert helpers.get_beneficiary_location_candidates.call_count == 2


@pytest.mark.parametrize("flag", [False, None, 1, "true"])
def test_only_json_true_changes_the_response(aggregator, flag):
    handler, helpers, candidate = aggregator
    helpers.get_beneficiary_location_candidates.return_value = [
        candidate(REQUEST, coordinates="37.34, -121.89")
    ]
    helpers.merge_organizations.return_value.to_dict.return_value = []
    assert invoke(handler, {**IDS, "include_beneficiary_location": flag}) == []
    helpers.load_city_coordinates.assert_not_called()


def test_current_location_with_no_organizations(aggregator):
    handler, helpers, candidate = aggregator
    helpers.get_beneficiary_location_candidates.return_value = [
        candidate(REQUEST, coordinates="invalid"),
        candidate(CURRENT, coordinates={"lat": 37.35, "lon": -121.88}),
        candidate(PROFILE, city="Chicago", state="IL"),
    ]
    helpers.merge_organizations.return_value.to_dict.return_value = []
    assert invoke(handler) == {"beneficiary_location": SAN_JOSE, "organizations": []}


def test_request_text_returns_only_matched_city(aggregator):
    handler, helpers, candidate = aggregator
    helpers.get_beneficiary_location_candidates.return_value = [
        candidate("requests.req_loc_text", address="12 Private St, San Jose, CA 95113"),
    ]
    assert invoke(handler)["beneficiary_location"] == SAN_JOSE


def test_profile_city_when_centroid_is_unavailable(aggregator):
    handler, helpers, candidate = aggregator
    helpers.load_city_coordinates.return_value = [
        dict(city_name="Edison", state_id="233.32", state_name="New_Jersey")
    ]
    helpers.get_beneficiary_location_candidates.return_value = [
        candidate(PROFILE, address="12 Private St", city="EDISON", state="233.32")
    ]
    assert invoke(handler)["beneficiary_location"] == {
        "city": "Edison", "state": "New Jersey", "display": "Edison, New Jersey"
    }


@pytest.mark.parametrize("city", [None, "N/A", "12 Private St", "Main_Street", "Broadway Apt B",
                                  "Oak Boulevard", "37.34, -121.89"])
def test_missing_or_unsafe_profile_city_is_null(aggregator, city):
    handler, helpers, candidate = aggregator
    helpers.get_beneficiary_location_candidates.return_value = [
        candidate(PROFILE, city=city, address="12 Private St")
    ]
    assert invoke(handler)["beneficiary_location"] is None


@pytest.mark.parametrize("latitude, expected", [(37.69, SAN_JOSE), (37.71, None)])
def test_city_radius_does_not_borrow_profile_city(aggregator, latitude, expected):
    """Points about 24 and 26 miles north of San Jose straddle the limit."""
    handler, helpers, candidate = aggregator
    helpers.get_beneficiary_location_candidates.return_value = [
        candidate(REQUEST, coordinates=f"{latitude}, -121.89"),
        candidate(PROFILE, city="Chicago", state="IL"),
    ]
    assert invoke(handler)["beneficiary_location"] == expected


def test_city_lookup_failure_keeps_distances_and_retries(aggregator):
    handler, helpers, candidate = aggregator
    helpers.get_beneficiary_location_candidates.return_value = [
        candidate(REQUEST, coordinates="37.34, -121.89")
    ]
    original = invoke(handler, IDS)
    # Fail only the label lookup, after distances were computed.
    with patch.object(handler._CITIES, "nearest_city", side_effect=RuntimeError):
        assert invoke(handler) == {"beneficiary_location": None, "organizations": original}
    assert invoke(handler)["beneficiary_location"] == SAN_JOSE


def test_cold_lookup_failure_retries_on_next_invocation(aggregator):
    handler, helpers, candidate = aggregator
    helpers.load_city_coordinates.side_effect = [RuntimeError("offline"), CITIES]
    helpers.get_beneficiary_location_candidates.return_value = [
        candidate(REQUEST, coordinates="37.34, -121.89")
    ]
    assert invoke(handler)["beneficiary_location"] is None
    assert helpers.load_city_coordinates.call_count == 1
    assert invoke(handler)["beneficiary_location"] == SAN_JOSE
    assert helpers.load_city_coordinates.call_count == 2


def test_ambiguous_city_without_state_is_null(aggregator):
    handler, helpers, candidate = aggregator
    helpers.load_city_coordinates.return_value = [
        dict(city_name="Portland", state_id="ME", lattitude=43.66, longitude=-70.25),
        dict(city_name="Portland", state_id="OR", lattitude=45.52, longitude=-122.68),
    ]
    helpers.get_beneficiary_location_candidates.return_value = [candidate(PROFILE, city="Portland")]
    assert invoke(handler)["beneficiary_location"] is None


def test_valid_na_region_code_is_preserved(aggregator):
    handler, helpers, candidate = aggregator
    helpers.load_city_coordinates.return_value = [
        dict(city_name="Lafia", state_code="NG-NA", lattitude=8.49, longitude=8.52)
    ]
    helpers.get_beneficiary_location_candidates.return_value = [
        candidate(REQUEST, coordinates="8.49, 8.52")
    ]
    assert invoke(handler)["beneficiary_location"]["display"] == "Lafia, NA"


def test_nearest_of_two_local_cities_uses_readable_region(aggregator, monkeypatch):
    handler, helpers, candidate = aggregator
    # Reverse lookup still uses local cities if address geocoding is disabled.
    monkeypatch.setenv("GEOCODER_PROVIDER", "none")
    helpers.load_city_coordinates.return_value = [
        dict(city_name="Yokohama", state_code="JP-14", lattitude=35.44, longitude=139.64),
        dict(city_name="Tokyo", state_code="JP-13", state_name="Tokyo",
             lattitude=35.68, longitude=139.69),
    ]
    helpers.get_beneficiary_location_candidates.return_value = [
        candidate(REQUEST, coordinates="35.65, 139.69")
    ]
    assert invoke(handler)["beneficiary_location"]["display"] == "Tokyo, Tokyo"


def test_no_candidates_does_not_return_search_default(aggregator):
    handler, helpers, _ = aggregator
    helpers.get_beneficiary_location.return_value = (None, None)
    helpers.get_beneficiary_location_candidates.return_value = []
    assert invoke(handler)["beneficiary_location"] is None
    helpers.load_city_coordinates.assert_not_called()
