"""Return the representatives of an organization (Issue #773).

The frontend sends an org_id; the API returns the users mapped to that
organization in user_org_map, with their name, address, email and contact
number from users.

Implementation is in progress; until then every request returns 501.
"""

import json
from typing import Any


def _response(status_code: int, body: dict[str, Any]) -> dict[str, Any]:
    """Build an API Gateway-compatible response."""
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
        },
        "body": json.dumps(body),
    }


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """Lambda entry point."""
    return _response(501, {"error": "Not implemented"})
