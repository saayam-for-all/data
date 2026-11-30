from unittest.mock import MagicMock

from botocore.exceptions import ClientError

from ..cloudwatch_client import fetch_alarms


def make_session(pages_by_type):
    session = MagicMock()
    client = session.client.return_value
    paginator = client.get_paginator.return_value

    def paginate(**kwargs):
        alarm_type = kwargs["AlarmTypes"][0]
        return iter(pages_by_type.get(alarm_type, [{}]))

    paginator.paginate.side_effect = paginate
    return session


def test_retrieves_active_alarm():
    session = make_session(
        {
            "MetricAlarm": [
                {
                    "MetricAlarms": [
                        {
                            "AlarmName": "example-api-errors",
                            "AlarmArn": "arn:aws:cloudwatch:us-east-1:123:alarm:test",
                            "StateValue": "ALARM",
                        }
                    ]
                }
            ]
        }
    )

    result = fetch_alarms("us-east-1", session)

    assert result["success"] is True
    assert len(result["alarms"]) == 1
    assert result["alarms"][0]["state"] == "ALARM"


def test_handles_multiple_pages():
    session = make_session(
        {
            "MetricAlarm": [
                {
                    "MetricAlarms": [
                        {
                            "AlarmName": "first",
                            "StateValue": "OK",
                        }
                    ]
                },
                {
                    "MetricAlarms": [
                        {
                            "AlarmName": "second",
                            "StateValue": "ALARM",
                        }
                    ]
                },
            ]
        }
    )

    result = fetch_alarms("us-east-1", session)

    assert result["success"] is True
    assert len(result["alarms"]) == 2


def test_empty_alarm_inventory():
    session = make_session({})

    result = fetch_alarms("us-east-1", session)

    assert result["success"] is True
    assert result["alarms"] == []


def test_cloudwatch_access_denied():
    session = MagicMock()
    paginator = session.client.return_value.get_paginator.return_value

    paginator.paginate.side_effect = ClientError(
        {
            "Error": {
                "Code": "AccessDenied",
                "Message": "Not authorized",
            }
        },
        "DescribeAlarms",
    )

    result = fetch_alarms("us-east-1", session)

    assert result["success"] is False
    assert result["alarms"] == []
    assert result["error"] == "ClientError"
