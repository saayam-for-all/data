import json
from unittest.mock import MagicMock, patch

from ..lambda_function import (
    build_health_response,
    lambda_handler,
)

ACCOUNT = "000000000000"
REGION = "us-east-1"


SERVICE = {
    "serviceId": "example-api",
    "serviceName": "Example API",
    "accountId": ACCOUNT,
    "region": REGION,
    "alarms": [
        {
            "name": "api-errors",
            "severity": "critical",
            "required": True,
            "description": "Elevated API errors",
            "issueKey": "errors",
        }
    ],
}


def make_snapshot(state):
    return {
        "region": REGION,
        "success": True,
        "error": None,
        "alarms": [
            {
                "name": "api-errors",
                "state": state,
                "arn": (f"arn:aws:cloudwatch:{REGION}:{ACCOUNT}:alarm:api-errors"),
                "stateChangedAt": None,
            }
        ],
    }


def test_complete_api_response():
    snapshots = {(ACCOUNT, REGION): make_snapshot("ALARM")}

    response = build_health_response(
        "production",
        [SERVICE],
        snapshots,
        observed_at="2026-11-17T15:00:00Z",
    )

    assert response["environment"] == "production"
    assert response["dataStatus"] == "complete"
    assert response["overallHealth"] == "critical"
    assert response["summary"]["criticalIssues"] == 1
    assert response["summary"]["monitoredServices"] == 1
    assert len(response["issues"]) == 1
    assert response["coverage"]["missingAlarmCount"] == 0
    assert len(response["serviceHealth"]) == 4

    assert set(response) == {
        "environment",
        "observedAt",
        "dataStatus",
        "overallHealth",
        "summary",
        "serviceHealth",
        "issues",
        "coverage",
    }


def test_recovered_alarm_response():
    response = build_health_response(
        "production",
        [SERVICE],
        {(ACCOUNT, REGION): make_snapshot("OK")},
    )

    assert response["overallHealth"] == "healthy"
    assert response["summary"]["criticalIssues"] == 0
    assert response["issues"] == []


def test_missing_alarm_response():
    response = build_health_response(
        "production",
        [SERVICE],
        {
            (ACCOUNT, REGION): {
                "success": True,
                "region": REGION,
                "alarms": [],
                "error": None,
            }
        },
    )

    assert response["overallHealth"] == "unknown"
    assert response["summary"]["unknownServices"] == 1
    assert response["coverage"]["missingAlarmCount"] == 1


@patch("cloudwatch_health.lambda_function.load_config")
def test_invalid_environment(mock_config):
    mock_config.return_value = {"production": {"services": []}}

    result = lambda_handler(
        {"queryStringParameters": {"environment": "invalid"}},
        None,
    )

    assert result["statusCode"] == 400


@patch("cloudwatch_health.lambda_function.fetch_alarms")
@patch("cloudwatch_health.lambda_function.boto3.Session")
@patch("cloudwatch_health.lambda_function.load_config")
def test_lambda_handler_success(
    mock_config,
    mock_session,
    mock_fetch,
):
    mock_config.return_value = {"production": {"services": [SERVICE]}}

    session = MagicMock()
    session.client.return_value.get_caller_identity.return_value = {"Account": ACCOUNT}

    mock_session.return_value = session
    mock_fetch.return_value = make_snapshot("ALARM")

    result = lambda_handler(
        {"queryStringParameters": {"environment": "production"}},
        None,
    )

    body = json.loads(result["body"])

    assert result["statusCode"] == 200
    assert body["overallHealth"] == "critical"
    assert body["summary"]["criticalIssues"] == 1
    assert body["dataStatus"] == "complete"

    mock_fetch.assert_called_once_with(
        REGION,
        session=session,
    )


@patch("cloudwatch_health.lambda_function.fetch_alarms")
@patch("cloudwatch_health.lambda_function.boto3.Session")
@patch("cloudwatch_health.lambda_function.load_config")
def test_unavailable_monitoring_response(
    mock_config,
    mock_session,
    mock_fetch,
):
    mock_config.return_value = {"production": {"services": [SERVICE]}}

    session = MagicMock()
    session.client.return_value.get_caller_identity.return_value = {"Account": ACCOUNT}

    mock_session.return_value = session

    mock_fetch.return_value = {
        "success": False,
        "region": REGION,
        "alarms": [],
        "error": "ClientError",
    }

    result = lambda_handler(
        {"queryStringParameters": None},
        None,
    )

    body = json.loads(result["body"])

    assert result["statusCode"] == 503
    assert body["dataStatus"] == "unavailable"
    assert body["overallHealth"] == "unknown"
    assert body["summary"]["unknownServices"] == 1


@patch("cloudwatch_health.lambda_function.load_config")
def test_invalid_configuration_returns_503(mock_config):
    mock_config.return_value = {
        "dev": {
            "services": [
                {
                    "serviceId": "api",
                    "serviceName": "API",
                    "accountId": "000000000000",
                    "region": "us-east-1",
                    "alarms": [
                        {
                            "name": "api-errors",
                            "severity": "high",
                            "required": True,
                        }
                    ],
                }
            ]
        }
    }

    result = lambda_handler(
        {"queryStringParameters": {"environment": "dev"}},
        None,
    )

    body = json.loads(result["body"])

    assert result["statusCode"] == 503
    assert body == {"error": "Infrastructure health data unavailable"}
