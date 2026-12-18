from datetime import datetime, timezone

from ..attention import (
    enrich_health_result,
    format_timestamp,
)
from ..health_summary import aggregate_health

ACCOUNT = "000000000000"
REGION = "us-east-1"


def make_service():
    return {
        "serviceId": "example-api",
        "serviceName": "Example API",
        "accountId": ACCOUNT,
        "region": REGION,
        "alarms": [
            {
                "name": "errors-critical",
                "severity": "critical",
                "required": True,
                "issueKey": "api-errors",
                "description": "High API error rate",
            },
            {
                "name": "errors-warning",
                "severity": "warning",
                "required": True,
                "issueKey": "api-errors",
                "description": "Elevated API error rate",
            },
        ],
    }


def make_snapshot(states):
    return {
        "success": True,
        "region": REGION,
        "error": None,
        "alarms": [
            {
                "name": name,
                "state": state,
                "arn": (f"arn:aws:cloudwatch:{REGION}:{ACCOUNT}:alarm:{name}"),
                "stateChangedAt": datetime(
                    2026,
                    11,
                    17,
                    15,
                    0,
                    tzinfo=timezone.utc,
                ),
            }
            for name, state in states.items()
        ],
    }


def build_result(services, snapshot):
    snapshots = {
        (ACCOUNT, REGION): snapshot,
    }

    result = aggregate_health(services, snapshots)

    return enrich_health_result(result, services, snapshots)


def test_critical_issue_record():
    service = make_service()

    result = build_result(
        [service],
        make_snapshot(
            {
                "errors-critical": "ALARM",
                "errors-warning": "OK",
            }
        ),
    )

    assert result["summary"]["criticalIssues"] == 1
    assert len(result["issues"]) == 1

    issue = result["issues"][0]

    assert issue["severity"] == "critical"
    assert issue["serviceId"] == "example-api"
    assert issue["alarmArn"] is not None
    assert issue["cloudWatchUrl"] is not None
    assert issue["stateChangedAt"].endswith("Z")


def test_deduplicates_warning_and_critical():
    service = make_service()

    result = build_result(
        [service],
        make_snapshot(
            {
                "errors-critical": "ALARM",
                "errors-warning": "ALARM",
            }
        ),
    )

    assert result["summary"]["criticalIssues"] == 1
    assert result["summary"]["criticalServices"] == 1
    assert len(result["issues"]) == 1
    assert result["issues"][0]["severity"] == "critical"


def test_missing_alarm_is_reported():
    service = make_service()

    result = build_result(
        [service],
        make_snapshot(
            {
                "errors-critical": "OK",
            }
        ),
    )

    assert result["coverage"]["missingAlarmCount"] == 1
    assert result["summary"]["unknownServices"] == 1
    assert len(result["issues"]) == 1
    assert result["issues"][0]["severity"] == "unknown"
    assert result["issues"][0]["alarmArn"] is None


def test_resolved_issues_disappear():
    service = make_service()

    result = build_result(
        [service],
        make_snapshot(
            {
                "errors-critical": "OK",
                "errors-warning": "OK",
            }
        ),
    )

    assert result["summary"]["criticalIssues"] == 0
    assert result["summary"]["affectedServices"] == 0
    assert result["issues"] == []


def test_issue_id_stable_across_refreshes():
    service = make_service()

    first = build_result(
        [service],
        make_snapshot(
            {
                "errors-critical": "ALARM",
                "errors-warning": "OK",
            }
        ),
    )

    second = build_result(
        [service],
        make_snapshot(
            {
                "errors-critical": "ALARM",
                "errors-warning": "OK",
            }
        ),
    )

    assert first["issues"][0]["id"] == second["issues"][0]["id"]


def test_missing_timestamp_is_null():
    assert format_timestamp(None) is None
