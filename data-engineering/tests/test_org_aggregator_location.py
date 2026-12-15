"""Local handler tests for #765. No AWS credentials or database required."""

import importlib
import json
import os
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import Mock, patch


AGGREGATOR = Path(__file__).resolve().parents[1] / "src" / "saayam-org-aggregator"
REQUEST = {"request_id": "REQ-765", "beneficiary_id": "USER-765"}
CITIES = [
    dict(city_name="Chicago", state_id="IL", lattitude=41.88, longitude=-87.63),
    dict(city_name="Santa Clara", state_id="CA", lattitude=37.35, longitude=-121.96),
    dict(city_name="San Jose", state_id="233.7", state_code="US-CA",
         lattitude=37.34, longitude=-121.89),
]
SAN_JOSE = {"city": "San Jose", "state": "CA", "display": "San Jose, CA"}


class BeneficiaryLocationTest(unittest.TestCase):
    """Run the real handler and distance code with fixed data at the helpers boundary."""

    def setUp(self):
        """Isolate the Lambda's imports and warm caches from other tests."""
        helpers = Mock()
        helpers.get_beneficiary_location.return_value = ("123 Private St", "Chicago")
        helpers.get_req_info.return_value = {"category": "Food"}
        helpers.load_city_coordinates.return_value = CITIES
        self.records = helpers.merge_organizations.return_value.to_dict
        self.records.return_value = [
            {"name": "Remote", "location": "Online"},
            {"name": "Meal Center", "location": "San Jose, CA", "_geo_address": "San Jose, CA"},
        ]
        with patch.dict(sys.modules, {"helpers": helpers}), patch.object(
            sys, "path", [str(AGGREGATOR), *sys.path]
        ):
            sys.modules.pop("distance", None)
            sys.modules.pop("lambda_function", None)
            self.handler = importlib.import_module("lambda_function")
            self.candidate = sys.modules["distance"].LocationCandidate
        self.candidates = helpers.get_beneficiary_location_candidates
        self.candidates.return_value = []
        self.loader = helpers.load_city_coordinates
        env = patch.dict(os.environ, {
            "GEOCODER_PROVIDER": "city_table", "CITY_TABLE_REFRESH_S": "3600",
        })
        env.start()
        self.addCleanup(env.stop)

    def call(self, **options):
        """Call through the JSON proxy entry point and decode the response."""
        event = {"body": json.dumps({**REQUEST, **options})}
        response = self.handler.lambda_handler(event, None)
        self.assertEqual(response["statusCode"], 200, response)
        return json.loads(response["body"])

    def location(self, *candidates):
        """Return just the city metadata from an opted-in request."""
        self.candidates.return_value = candidates
        return self.call(include_beneficiary_location=True)["beneficiary_location"]

    def test_request_wins_and_sorted_organizations_are_unchanged(self):
        """A different profile city must not replace the distance origin."""
        self.candidates.return_value = [
            self.candidate("requests.req_loc", coordinates="POINT(-121.90 37.33)"),
            self.candidate("user_locations.curr_loc", coordinates="41.88, -87.63"),
            self.candidate("users.profile_address", city="Chicago", state="IL"),
        ]
        response = self.handler.lambda_handler(
            dict(REQUEST, include_beneficiary_location=True, sort_by="distance"), None
        )
        self.candidates.assert_called_once_with("REQ-765", "USER-765")
        body = json.loads(response["body"])
        self.assertEqual(body["beneficiary_location"], SAN_JOSE)
        legacy = self.call(sort_by="distance")
        self.assertEqual(body["organizations"], legacy)
        self.assertEqual(legacy[0], {
            "name": "Meal Center", "location": "San Jose, CA", "distance": 0.9,
            "distance_unit": "miles", "distance_status": "ok",
            "distance_method": "city_centroid",
        })
        self.assertEqual(legacy[1]["distance_status"], "online")
        self.loader.assert_called_once_with()

    def test_only_json_true_changes_the_response(self):
        """Legacy clients keep the array, even for a truthy string."""
        self.records.return_value = []
        self.candidates.return_value = [
            self.candidate("requests.req_loc", coordinates="37.34,-121.89")
        ]
        self.assertEqual(self.call(), [])
        for flag in (False, "true", "false", 1, None):
            self.assertEqual(self.call(include_beneficiary_location=flag), [])
        self.loader.assert_not_called()
        self.assertEqual(self.call(include_beneficiary_location=True),
                         {"organizations": [], "beneficiary_location": SAN_JOSE})

    def test_current_location_ewkb_precedes_profile(self):
        """Use the saved point when the request coordinates are unusable."""
        ewkb = struct.pack("<BIIdd", 1, 0x20000001, 4326, -121.89, 37.34).hex()
        self.assertEqual(self.location(
            self.candidate("requests.req_loc", coordinates="POINT(-300 95)"),
            self.candidate("user_locations.curr_loc", coordinates=ewkb),
            self.candidate("users.profile_address", city="Chicago", state="IL"),
        ), SAN_JOSE)

    def test_profile_and_text_never_echo_the_address(self):
        """Only a city record may supply a label for a free-text address."""
        address = "123 Private St, San Jose, CA 95113"
        self.assertEqual(self.location(self.candidate(
            "users.profile_address", address=address, city="San Jose", state="233.7"
        )), SAN_JOSE)
        self.assertEqual(self.location(
            self.candidate("requests.req_loc_text", address=address)
        ), SAN_JOSE)
        self.assertIsNone(self.location(
            self.candidate("requests.req_loc_text", address="123 Private St")
        ))

    def test_profile_without_a_centroid_uses_only_structured_fields(self):
        """A missing table match must not expose a state key or profile street."""
        profile = self.candidate("users.profile_address", city="Half_Moon_Bay",
                                 state="233.7", state_name="California",
                                 address="123 Private St")
        self.assertEqual(self.location(profile), {
            "city": "Half Moon Bay", "state": "California",
            "display": "Half Moon Bay, California",
        })
        for bad_city in ("123 Private St", "Main Street", "37.3, -121.9", "N/A", None):
            profile.city = bad_city
            self.assertIsNone(self.location(profile))

    def test_no_origin_or_no_nearby_city(self):
        """Do not substitute the profile or GenAI search default for the origin."""
        self.assertIsNone(self.location())
        self.assertIsNone(self.location(
            self.candidate("requests.req_loc", coordinates="0,0"),
            self.candidate("users.profile_address", city="Chicago", state="IL"),
        ))

    def test_radius_and_invalid_coordinates(self):
        """Ignore invalid rows and reject centres outside the 25-mile radius."""
        self.loader.return_value = [
            dict(city_name="Invalid", lattitude=999, longitude=0),
            dict(city_name="Quito", state_id="10.1", latitude=-0.22, longitude=-78.51),
        ]
        near = self.candidate("requests.req_loc", coordinates="0.14,-78.51")
        far = self.candidate("requests.req_loc", coordinates="0.15,-78.51")
        self.assertEqual(self.location(near), {
            "city": "Quito", "state": None, "display": "Quito",
        })
        self.assertIsNone(self.location(far))

    def test_coordinates_do_not_require_forward_geocoding(self):
        """A stored point can be labeled locally with the forward provider disabled."""
        os.environ["GEOCODER_PROVIDER"] = "none"
        self.assertEqual(self.location(
            self.candidate("requests.req_loc", coordinates="37.34,-121.89")
        ), SAN_JOSE)

    def test_table_failure_is_optional_and_retries_next_request(self):
        """Even with no organizations, an unavailable city index can recover."""
        self.records.return_value = []
        self.loader.side_effect = [RuntimeError("unavailable"), CITIES]
        origin = self.candidate("requests.req_loc", coordinates="37.34,-121.89")
        self.assertIsNone(self.location(origin))
        self.assertEqual(self.location(origin), SAN_JOSE)
        self.assertEqual(self.loader.call_count, 2)

    def test_reverse_lookup_failure_preserves_distances(self):
        """An unexpected display failure cannot erase successful distance work."""
        self.candidates.return_value = [
            self.candidate("requests.req_loc", coordinates="37.34,-121.89")
        ]
        expected = self.call()
        with patch.object(self.handler, "beneficiary_location", side_effect=ValueError):
            self.assertEqual(self.call(include_beneficiary_location=True),
                             {"organizations": expected, "beneficiary_location": None})
