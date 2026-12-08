import json
import logging
import os
from datetime import UTC, datetime
from pathlib import Path

import boto3

from .attention import enrich_health_result
from .cloudwatch_client import fetch_alarms
from .config_validator import ConfigurationError, validate_config
from .health_summary import aggregate_health

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

CONFIG_PATH = Path(__file__).with_name("service_config.json")


def utc_timestamp():
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def load_config():
    with CONFIG_PATH.open("r", encoding="utf-8") as file:
        return json.load(file)


def make_response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Cache-Control": "no-store",
        },
        "body": json.dumps(body),
    }


def validate_environment(event, config):
    params = event.get("queryStringParameters") or {}
    environment = params.get("environment", "production")

    if not isinstance(environment, str):
        raise ValueError("Invalid environment")

    if environment not in config:
        raise ValueError("Invalid environment")

    return environment


def build_health_response(
    environment,
    services,
    snapshots,
    observed_at=None,
):
    """
    Build the UI-ready infrastructure health response.

    This function is independent of AWS and can be
    tested with mocked alarm snapshots.
    """
    result = aggregate_health(services, snapshots)

    result = enrich_health_result(
        result,
        services,
        snapshots,
    )

    return {
        "environment": environment,
        "observedAt": observed_at or utc_timestamp(),
        "dataStatus": result["dataStatus"],
        "overallHealth": result["overallHealth"],
        "summary": result["summary"],
        "serviceHealth": result["serviceHealth"],
        "issues": result["issues"],
        "coverage": result["coverage"],
    }


def lambda_handler(event, context):
    event = event or {}

    try:
        config = validate_config(load_config())
        environment = validate_environment(event, config)

        services = config[environment]["services"]

        required_scopes = {
            (service["accountId"], service["region"]) for service in services
        }

        snapshots = {}

        if required_scopes:
            # The Lambda execution role supplies credentials
            # in AWS. Locally, AWS_PROFILE can select saayam.
            session = boto3.Session(profile_name=os.getenv("AWS_PROFILE") or None)

            # Identify the account for the active credentials.
            identity = session.client("sts").get_caller_identity()
            current_account = identity["Account"]

            for account_id, region in sorted(required_scopes):
                if account_id != current_account:
                    logger.warning(
                        "Account %s requires cross-account access",
                        account_id,
                    )

                    snapshots[(account_id, region)] = {
                        "region": region,
                        "success": False,
                        "alarms": [],
                        "error": "CrossAccountNotConfigured",
                    }
                    continue

                snapshots[(account_id, region)] = fetch_alarms(
                    region,
                    session=session,
                )

        response = build_health_response(
            environment,
            services,
            snapshots,
        )

        http_status = 503 if response["dataStatus"] == "unavailable" else 200

        return make_response(http_status, response)
    except ConfigurationError:
        logger.error("Invalid infrastructure monitoring configuration")
        return make_response(
            503,
            {"error": "Infrastructure health data unavailable"},
        )
    except ValueError:
        return make_response(
            400,
            {"error": "Invalid infrastructure health request"},
        )

    except Exception:
        logger.exception("Infrastructure health request failed")

        return make_response(
            503,
            {"error": "Infrastructure health data unavailable"},
        )
