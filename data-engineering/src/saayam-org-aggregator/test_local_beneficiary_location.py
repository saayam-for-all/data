import csv
import json
import os
from lambda_function import lambda_handler


def load_sample_cities():
    cities_path = os.path.abspath(
        os.path.join(
            os.path.dirname(__file__),
            "..",
            "..",
            "..",
            "data-analytics",
            "mock-data-generation",
            "cities.csv",
        )
    )
    rows = []
    with open(cities_path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append({
                "city_name": r["city_name"],
                "state_id": r["state_id"],
                "latitude": float(r["lattitude"]),
                "longitude": float(r["longitude"]),
            })
    return rows


def main():
    cities = load_sample_cities()
    sample_orgs = [
        {
            "name": "Bay Area Community Aid",
            "location": "San Jose, CA",
            "distance_miles": 3.4,
            "db_or_ai": "db",
        }
    ]

    # Case 1: Request location present (req_loc)
    req_1 = {
        "request_id": "REQ-000001",
        "beneficiary_id": "SID-00-000-000-091",
        "req_loc": "Suffolk, VA",
        "category": "Housing Support",
        "skip_remote_fetch": True,
        "organizations": sample_orgs,
        "cities_rows": cities,
    }
    res_1 = lambda_handler(req_1, None)
    print("Case 1 (req_loc):")
    print("Request:", json.dumps({k: v for k, v in req_1.items() if k != "cities_rows"}, indent=2))
    print("Response:", json.dumps(json.loads(res_1["body"]), indent=2))

    # Case 2: Coordinates only (San Jose approx coords -> nearest city in cities.csv)
    req_2 = {
        "request_id": "REQ-000002",
        "beneficiary_id": "SID-00-000-000-312",
        "user_curr_loc": "SRID=4326;POINT(-121.8863 37.3382)",
        "category": "Food Assistance",
        "skip_remote_fetch": True,
        "organizations": sample_orgs,
        "cities_rows": cities,
    }
    res_2 = lambda_handler(req_2, None)
    print("\nCase 2 (coordinates -> nearest city):")
    print("Request:", json.dumps({k: v for k, v in req_2.items() if k != "cities_rows"}, indent=2))
    print("Response:", json.dumps(json.loads(res_2["body"]), indent=2))

    # Case 3: No location known -> null
    req_3 = {
        "request_id": "REQ-000999",
        "beneficiary_id": "SID-00-000-999-999",
        "location": "San Jose, CA",
        "category": "Food Assistance",
        "skip_remote_fetch": True,
        "organizations": sample_orgs,
        "cities_rows": cities,
    }
    res_3 = lambda_handler(req_3, None)
    print("\nCase 3 (no location -> null):")
    print("Request:", json.dumps({k: v for k, v in req_3.items() if k != "cities_rows"}, indent=2))
    print("Response:", json.dumps(json.loads(res_3["body"]), indent=2))


if __name__ == "__main__":
    main()