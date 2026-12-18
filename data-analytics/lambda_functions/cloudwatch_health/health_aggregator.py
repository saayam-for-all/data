def classify_service(service, alarms_by_name):
    """
    Classify a service using its configured CloudWatch alarms.

    Precedence:
        critical > warning > unknown > healthy

    Returns:
        (status, active_issues, monitoring_gaps)
    """
    active_issues = []
    monitoring_gaps = []

    for expected in service["alarms"]:
        name = expected["name"]
        alarm = alarms_by_name.get(name)

        if alarm is None:
            if expected.get("required", True):
                monitoring_gaps.append(
                    {"name": name, "reason": "Required alarm missing"}
                )
            continue

        state = alarm["state"]

        if state == "ALARM":
            active_issues.append(
                {
                    "name": name,
                    "severity": expected["severity"],
                    "description": expected.get("description", name),
                    "issueKey": expected.get("issueKey", name),
                }
            )

        elif state == "INSUFFICIENT_DATA":
            if expected.get("required", True):
                monitoring_gaps.append(
                    {"name": name, "reason": "Insufficient monitoring data"}
                )

        elif state != "OK":
            if expected.get("required", True):
                monitoring_gaps.append(
                    {"name": name, "reason": "Unrecognized alarm state"}
                )

    severities = {issue["severity"] for issue in active_issues}

    if "critical" in severities:
        status = "critical"
    elif "warning" in severities:
        status = "warning"
    elif monitoring_gaps:
        status = "unknown"
    else:
        status = "healthy"

    return status, active_issues, monitoring_gaps
