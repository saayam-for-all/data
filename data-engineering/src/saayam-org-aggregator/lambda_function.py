import json
from concurrent.futures import ThreadPoolExecutor
from helpers import (
    get_ai_orgs,
    get_beneficiary_location,
    get_orgs_from_db,
    merge_organizations,
)


def lambda_handler(event, context):
    try:
        raw_body = event.get("body") if isinstance(event, dict) else None
        body = json.loads(raw_body) if isinstance(raw_body, str) else (event or {})

        subject = body.get("subject")
        description = body.get("description")
        location = body.get("location")
        category = body.get("category")
        request_id = body.get("request_id")
        beneficiary_id = body.get("beneficiary_id")

        beneficiary_location = get_beneficiary_location(
            request_id=request_id,
            beneficiary_id=beneficiary_id,
            req_loc=body.get("req_loc"),
            user_curr_loc=body.get("user_curr_loc"),
            profile_city=body.get("profile_city"),
            profile_state=body.get("profile_state"),
            cities_rows=body.get("cities_rows"),
        )

        # Fallback search location to beneficiary city display if explicit location wasn't passed
        effective_location = location or (
            beneficiary_location["display"] if beneficiary_location else None
        )

        if not effective_location or not category:
            return {
                "statusCode": 400,
                "body": json.dumps({
                    "error": "location and category are required fields",
                    "beneficiary_location": beneficiary_location,
                }),
            }

        # Allow pre-supplied org lists in local/unit tests when skip_remote_fetch=True
        if body.get("skip_remote_fetch"):
            records = body.get("organizations", [])
        else:
            with ThreadPoolExecutor() as executor:
                db_future = executor.submit(get_orgs_from_db, effective_location, category)
                ai_future = executor.submit(
                    get_ai_orgs, subject, description, effective_location
                )

                db_organizations = db_future.result()
                genAI_organizations = ai_future.result()

            combined_list = merge_organizations(db_organizations, genAI_organizations)
            records = combined_list.to_dict(orient="records")

        response_payload = {
            "orgAggregatorList": records,
            "organizations": records,
            "beneficiary_location": beneficiary_location,
        }

        return {
            "statusCode": 200,
            "headers": {
                "Content-Type": "application/json",
                "Access-Control-Allow-Origin": "*",
            },
            "body": json.dumps(response_payload),
        }

    except json.JSONDecodeError as e:
        return {
            "statusCode": 400,
            "body": json.dumps({"error": f"Invalid JSON in request body: {str(e)}"}),
        }
    except Exception as e:
        return {
            "statusCode": 500,
            "body": json.dumps({"error": f"Internal server error: {str(e)}"}),
        }