from ..health_summary import aggregate_health

ACCOUNT = "000000000000"
REGION = "us-east-1"


def make_service(service_id, severity="critical"):
    return {
        "serviceId": service_id,
        "serviceName": service_id,
        "accountId": ACCOUNT,
        "region": REGION,
        "alarms": [
            {
                "name": f"{service_id}-alarm",
                "severity": severity,
                "required": True,
            }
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
            }
            for name, state in states.items()
        ],
    }


def test_summary_counts_and_chart():
    services = [
        make_service("api"),
        make_service("database", "warning"),
        make_service("auth"),
        make_service("worker"),
    ]

    snapshot = make_snapshot(
        {
            "api-alarm": "ALARM",
            "database-alarm": "ALARM",
            "auth-alarm": "OK",
        }
    )

    result = aggregate_health(
        services,
        {(ACCOUNT, REGION): snapshot},
    )

    summary = result["summary"]

    assert summary["monitoredServices"] == 4
    assert summary["criticalServices"] == 1
    assert summary["warningServices"] == 1
    assert summary["affectedServices"] == 2
    assert summary["unknownServices"] == 1
    assert result["overallHealth"] == "critical"

    chart = {item["status"]: item["count"] for item in result["serviceHealth"]}

    assert chart == {
        "healthy": 1,
        "warning": 1,
        "critical": 1,
        "unknown": 1,
    }

    assert sum(chart.values()) == 4


def test_empty_inventory():
    result = aggregate_health([], {})

    assert result["overallHealth"] == "unknown"
    assert result["dataStatus"] == "complete"
    assert result["summary"]["monitoredServices"] == 0
    assert result["summary"]["affectedServices"] == 0
    assert all(item["percentage"] == 0 for item in result["serviceHealth"])


def test_failed_cloudwatch_read():
    services = [make_service("api")]

    failed_snapshot = {
        "success": False,
        "alarms": [],
        "region": REGION,
        "error": "ClientError",
    }

    result = aggregate_health(
        services,
        {(ACCOUNT, REGION): failed_snapshot},
    )

    assert result["dataStatus"] == "unavailable"
    assert result["overallHealth"] == "unknown"
    assert result["summary"]["unknownServices"] == 1
    assert REGION in result["coverage"]["failedRegions"]


def test_partial_region_failure():
    services = [
        make_service("api"),
        {
            **make_service("database"),
            "region": "us-west-1",
        },
    ]

    snapshots = {
        (ACCOUNT, REGION): make_snapshot(
            {
                "api-alarm": "OK",
            }
        ),
    }

    result = aggregate_health(
        services,
        snapshots,
    )

    assert result["dataStatus"] == "partial"
    assert result["overallHealth"] == "unknown"
    assert result["summary"]["unknownServices"] == 1
    assert result["summary"]["monitoredServices"] == 2


def test_healthy_services():
    services = [
        make_service("api"),
        make_service("database"),
    ]

    snapshot = make_snapshot(
        {
            "api-alarm": "OK",
            "database-alarm": "OK",
        }
    )

    result = aggregate_health(
        services,
        {(ACCOUNT, REGION): snapshot},
    )

    assert result["overallHealth"] == "healthy"
    assert result["summary"]["affectedServices"] == 0
    assert result["summary"]["unknownServices"] == 0


def test_multiple_alarms_do_not_double_count_service():
    service = make_service("api")

    service["alarms"].append(
        {
            "name": "api-latency",
            "severity": "critical",
            "required": True,
        }
    )

    snapshot = make_snapshot(
        {
            "api-alarm": "ALARM",
            "api-latency": "ALARM",
        }
    )

    result = aggregate_health(
        [service],
        {(ACCOUNT, REGION): snapshot},
    )

    assert result["summary"]["criticalServices"] == 1
    assert result["summary"]["affectedServices"] == 1
