# Issue #765 - Beneficiary Location Validation

## Implementation

- Reuses the existing beneficiary distance origin.
- Resolves city-level location using cached cities-table records.
- Returns city, state and display without beneficiary street addresses.
- Returns null when the city cannot be resolved.
- Selects equally distant cities deterministically.
- Preserves the legacy organizations array by default.

## API contract

Set include_beneficiary_location to true to receive the
beneficiary_location object alongside the organizations list.

Existing callers without this flag retain the original array.

## Contributor attribution

Built upon Unmesh Achar's implementation (b9d5b84).

Additional contributions:
- Deterministic nearest-city selection.
- Six targeted regression tests.
- Reproducible Lambda request/response evidence test.

## Validation results

- 23 inherited tests passed.
- 7 additional tests passed.
- Total: 30 passed in 0.31 seconds.
- Five sample Lambda invocation scenarios returned HTTP 200.
- Zero external geocoding calls in the evidence scenarios.

Tests use synthetic IDs and mocked database and AWS dependencies.

## Maintainer verification

- Confirm the opt-in API contract with the frontend team.
- Confirm the 25-mile nearest-city lookup limit.
- Verify against the live database and deployed Lambda.
- No AWS resources were modified or deployed.

## Actual Lambda execution evidence

Response bodies are decoded for readability.

```text
request_id: REQ-SAMPLE-765
beneficiary_id: DEMO-USER-765
distance origin: requests.req_loc ok
geocode cache hits/misses: 0 2 external calls: 0
organization count: 3
request_id: REQ-SAMPLE-765
beneficiary_id: DEMO-USER-765
distance origin: user_locations.curr_loc ok
geocode cache hits/misses: 2 2 external calls: 0
organization count: 3
request_id: REQ-SAMPLE-765
beneficiary_id: DEMO-USER-765
distance origin: users.profile_address ok
geocode cache hits/misses: 4 3 external calls: 0
organization count: 3
request_id: REQ-SAMPLE-765
beneficiary_id: DEMO-USER-765
distance origin: None unknown_location
geocode cache hits/misses: 4 3 external calls: 0
organization count: 3
request_id: REQ-SAMPLE-765
beneficiary_id: DEMO-USER-765
distance origin: requests.req_loc ok
geocode cache hits/misses: 6 3 external calls: 0
organization count: 3

=== ISSUE #765 REQUEST/RESPONSE EVIDENCE ===
[
  {
    "scenario": "Request location priority",
    "request": {
      "request_id": "REQ-SAMPLE-765",
      "beneficiary_id": "DEMO-USER-765",
      "include_beneficiary_location": true
    },
    "response": {
      "statusCode": 200,
      "headers": {
        "Content-Type": "application/json",
        "Access-Control-Allow-Origin": "*"
      },
      "body": {
        "beneficiary_location": {
          "city": "San Jose",
          "state": "CA",
          "display": "San Jose, CA"
        },
        "organizations": [
          {
            "name": "Online",
            "location": "online",
            "distance": null,
            "distance_unit": "miles",
            "distance_method": "straight_line",
            "distance_status": "online"
          },
          {
            "name": "Lake Pantry",
            "location": "Chicago, IL",
            "distance": 1837.9,
            "distance_unit": "miles",
            "distance_method": "city_centroid",
            "distance_status": "ok"
          },
          {
            "name": "Bay Pantry",
            "distance": 0.0,
            "distance_unit": "miles",
            "distance_method": "city_centroid",
            "distance_status": "ok"
          }
        ]
      }
    }
  },
  {
    "scenario": "Current location fallback",
    "request": {
      "request_id": "REQ-SAMPLE-765",
      "beneficiary_id": "DEMO-USER-765",
      "include_beneficiary_location": true
    },
    "response": {
      "statusCode": 200,
      "headers": {
        "Content-Type": "application/json",
        "Access-Control-Allow-Origin": "*"
      },
      "body": {
        "beneficiary_location": {
          "city": "San Jose",
          "state": "CA",
          "display": "San Jose, CA"
        },
        "organizations": [
          {
            "name": "Online",
            "location": "online",
            "distance": null,
            "distance_unit": "miles",
            "distance_method": "straight_line",
            "distance_status": "online"
          },
          {
            "name": "Lake Pantry",
            "location": "Chicago, IL",
            "distance": 1837.9,
            "distance_unit": "miles",
            "distance_method": "city_centroid",
            "distance_status": "ok"
          },
          {
            "name": "Bay Pantry",
            "distance": 0.0,
            "distance_unit": "miles",
            "distance_method": "city_centroid",
            "distance_status": "ok"
          }
        ]
      }
    }
  },
  {
    "scenario": "Profile address fallback",
    "request": {
      "request_id": "REQ-SAMPLE-765",
      "beneficiary_id": "DEMO-USER-765",
      "include_beneficiary_location": true
    },
    "response": {
      "statusCode": 200,
      "headers": {
        "Content-Type": "application/json",
        "Access-Control-Allow-Origin": "*"
      },
      "body": {
        "beneficiary_location": {
          "city": "San Jose",
          "state": "CA",
          "display": "San Jose, CA"
        },
        "organizations": [
          {
            "name": "Online",
            "location": "online",
            "distance": null,
            "distance_unit": "miles",
            "distance_method": "straight_line",
            "distance_status": "online"
          },
          {
            "name": "Lake Pantry",
            "location": "Chicago, IL",
            "distance": 1837.9,
            "distance_unit": "miles",
            "distance_method": "city_centroid",
            "distance_status": "ok"
          },
          {
            "name": "Bay Pantry",
            "distance": 0.0,
            "distance_unit": "miles",
            "distance_method": "city_centroid",
            "distance_status": "ok"
          }
        ]
      }
    }
  },
  {
    "scenario": "Unknown beneficiary location",
    "request": {
      "request_id": "REQ-SAMPLE-765",
      "beneficiary_id": "DEMO-USER-765",
      "include_beneficiary_location": true
    },
    "response": {
      "statusCode": 200,
      "headers": {
        "Content-Type": "application/json",
        "Access-Control-Allow-Origin": "*"
      },
      "body": {
        "beneficiary_location": null,
        "organizations": [
          {
            "name": "Online",
            "location": "online",
            "distance": null,
            "distance_unit": "miles",
            "distance_method": "straight_line",
            "distance_status": "online"
          },
          {
            "name": "Lake Pantry",
            "location": "Chicago, IL",
            "distance": null,
            "distance_unit": "miles",
            "distance_method": "straight_line",
            "distance_status": "unknown_location"
          },
          {
            "name": "Bay Pantry",
            "distance": null,
            "distance_unit": "miles",
            "distance_method": "straight_line",
            "distance_status": "unknown_location"
          }
        ]
      }
    }
  },
  {
    "scenario": "Legacy response compatibility",
    "request": {
      "request_id": "REQ-SAMPLE-765",
      "beneficiary_id": "DEMO-USER-765"
    },
    "response": {
      "statusCode": 200,
      "headers": {
        "Content-Type": "application/json",
        "Access-Control-Allow-Origin": "*"
      },
      "body": [
        {
          "name": "Online",
          "location": "online",
          "distance": null,
          "distance_unit": "miles",
          "distance_method": "straight_line",
          "distance_status": "online"
        },
        {
          "name": "Lake Pantry",
          "location": "Chicago, IL",
          "distance": 1837.9,
          "distance_unit": "miles",
          "distance_method": "city_centroid",
          "distance_status": "ok"
        },
        {
          "name": "Bay Pantry",
          "distance": 0.0,
          "distance_unit": "miles",
          "distance_method": "city_centroid",
          "distance_status": "ok"
        }
      ]
    }
  }
]
=== END EVIDENCE ===
.
1 passed, 29 deselected in 0.06s
```
