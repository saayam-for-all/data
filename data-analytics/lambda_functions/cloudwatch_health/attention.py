from datetime import datetime, timezone
from urllib.parse import quote

SEVERITY_ORDER = {
    "critical": 0,
    "warning": 1,
    "unknown": 2,
}


def format_timestamp(value):
    """Convert a CloudWatch timestamp to UTC ISO 8601."""
    if value is None:
        return None

    if isinstance(value, datetime):
        if value.tzinfo is None:
            return None

        value = value.astimezone(timezone.utc)
        return value.isoformat().replace("+00:00", "Z")

    if isinstance(value, str):
        return value

    return None


def cloudwatch_alarm_url(region, alarm_name):
    """Build the CloudWatch alarm investigation URL."""
    if not region or not alarm_name:
        return None

    encoded_name = quote(alarm_name, safe="")

    return (
        f"https://{region}.console.aws.amazon.com"
        f"/cloudwatch/home?region={region}"
        f"#alarmsV2:alarm/{encoded_name}"
    )


def build_attention_records(service_results, services, snapshots):
    """
    Build the dashboard's Issues Requiring Attention list.

    Deduplication:
    The same issueKey within an account, region, and
    service produces one active issue. Critical wins
    over Warning for duplicate logical issues.
    """
    issues_by_id = {}
    missing_alarm_count = 0

    config_by_scope = {
        (
            service["accountId"],
            service["region"],
            service["serviceId"],
        ): service
        for service in services
    }

    for result in service_results:
        account_id = result["accountId"]
        region = result["region"]
        service_id = result["serviceId"]

        scope = (account_id, region, service_id)
        service = config_by_scope[scope]

        prefix = f"{account_id}:{region}:{service_id}"

        snapshot = snapshots.get((account_id, region))

        alarms_by_name = {}

        if snapshot and snapshot.get("success"):
            alarms_by_name = {alarm["name"]: alarm for alarm in snapshot["alarms"]}

        # Active Critical and Warning alarms
        for active in result["activeIssues"]:
            name = active["name"]
            alarm = alarms_by_name.get(name, {})

            issue_key = active.get("issueKey") or name
            issue_id = f"{prefix}:{issue_key}"

            severity = active["severity"]

            arn = alarm.get("arn")
            timestamp = format_timestamp(alarm.get("stateChangedAt"))

            record = {
                "id": issue_id,
                "serviceId": service_id,
                "serviceName": result["serviceName"],
                "description": active.get("description", name),
                "severity": severity,
                "alarmArn": arn,
                "region": region,
                "stateChangedAt": timestamp,
                "cloudWatchUrl": (cloudwatch_alarm_url(region, name) if arn else None),
            }

            previous = issues_by_id.get(issue_id)

            if (
                previous is None
                or SEVERITY_ORDER[severity] < SEVERITY_ORDER[previous["severity"]]
            ):
                issues_by_id[issue_id] = record

        # Missing monitoring and insufficient data
        for gap in result["monitoringGaps"]:
            name = gap.get("name")

            if gap["reason"] == "Required alarm missing":
                missing_alarm_count += 1

            gap_key = name or "cloudwatch-unavailable"
            issue_id = f"{prefix}:monitoring:{gap_key}"

            alarm = alarms_by_name.get(name, {})

            issues_by_id[issue_id] = {
                "id": issue_id,
                "serviceId": service_id,
                "serviceName": result["serviceName"],
                "description": gap["reason"],
                "severity": "unknown",
                "alarmArn": alarm.get("arn"),
                "region": region,
                "stateChangedAt": None,
                "cloudWatchUrl": (
                    cloudwatch_alarm_url(region, name) if alarm.get("arn") else None
                ),
            }

    issues = sorted(
        issues_by_id.values(),
        key=lambda issue: (
            SEVERITY_ORDER[issue["severity"]],
            issue["serviceId"],
            issue["id"],
        ),
    )

    critical_count = sum(issue["severity"] == "critical" for issue in issues)

    return {
        "issues": issues,
        "criticalIssues": critical_count,
        "missingAlarmCount": missing_alarm_count,
    }


def enrich_health_result(result, services, snapshots):
    """
    Add attention records and missing-alarm counts
    to the existing aggregated health result.
    """
    attention = build_attention_records(
        result["services"],
        services,
        snapshots,
    )

    result["issues"] = attention["issues"]

    result["summary"]["criticalIssues"] = attention["criticalIssues"]

    result["coverage"]["missingAlarmCount"] = attention["missingAlarmCount"]

    return result
