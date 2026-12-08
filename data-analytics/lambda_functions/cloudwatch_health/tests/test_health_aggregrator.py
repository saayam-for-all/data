from ..health_aggregator import classify_service

SERVICE = {
    "serviceId": "example-api",
    "alarms": [
        {"name": "critical-errors", "severity": "critical", "required": True},
        {"name": "warning-latency", "severity": "warning", "required": True},
    ],
}


def test_healthy_service():
    alarms = {"critical-errors": {"state": "OK"}, "warning-latency": {"state": "OK"}}

    status, issues, gaps = classify_service(SERVICE, alarms)

    assert status == "healthy"
    assert issues == []
    assert gaps == []


def test_critical_service():
    alarms = {"critical-errors": {"state": "ALARM"}, "warning-latency": {"state": "OK"}}

    status, issues, gaps = classify_service(SERVICE, alarms)

    assert status == "critical"
    assert len(issues) == 1


def test_warning_service():
    alarms = {"critical-errors": {"state": "OK"}, "warning-latency": {"state": "ALARM"}}

    status, issues, gaps = classify_service(SERVICE, alarms)

    assert status == "warning"
    assert len(issues) == 1


def test_missing_required_alarm():
    alarms = {"critical-errors": {"state": "OK"}}

    status, issues, gaps = classify_service(SERVICE, alarms)

    assert status == "unknown"
    assert len(gaps) == 1


def test_insufficient_data():
    alarms = {
        "critical-errors": {"state": "OK"},
        "warning-latency": {"state": "INSUFFICIENT_DATA"},
    }

    status, issues, gaps = classify_service(SERVICE, alarms)

    assert status == "unknown"
    assert len(gaps) == 1


def test_critical_precedence_with_monitoring_gap():
    alarms = {"critical-errors": {"state": "ALARM"}}

    status, issues, gaps = classify_service(SERVICE, alarms)

    assert status == "critical"
    assert len(issues) == 1
    assert len(gaps) == 1
