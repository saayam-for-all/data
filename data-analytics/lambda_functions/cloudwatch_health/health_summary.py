from collections import Counter

from .health_aggregator import classify_service

STATUS_ORDER = (
    "critical",
    "warning",
    "unknown",
    "healthy",
)

CHART_ORDER = (
    "healthy",
    "warning",
    "critical",
    "unknown",
)


def aggregate_health(services, alarm_snapshots):
    """
    Aggregate health across configured services.

    services:
        List of configured service dictionaries.

    alarm_snapshots:
        Dictionary keyed by (accountId, region).

        Each value is a fetch_alarms() result:
        {
            "success": bool,
            "alarms": list,
            "region": str,
            "error": str | None
        }

    Returns summary counts, service-health chart
    data, monitoring coverage, and per-service results.
    """

    counts = Counter()
    service_results = []
    failed_regions = set()
    successful_scopes = 0

    required_scopes = {
        (service["accountId"], service["region"]) for service in services
    }

    for account_id, region in required_scopes:
        snapshot = alarm_snapshots.get((account_id, region))

        if snapshot and snapshot.get("success"):
            successful_scopes += 1
        else:
            failed_regions.add(region)

    for service in services:
        scope = (
            service["accountId"],
            service["region"],
        )

        snapshot = alarm_snapshots.get(scope)

        if not snapshot or not snapshot.get("success"):
            status = "unknown"
            issues = []
            gaps = [
                {
                    "reason": "CloudWatch monitoring unavailable",
                    "accountId": scope[0],
                    "region": scope[1],
                }
            ]
        else:
            alarms_by_name = {alarm["name"]: alarm for alarm in snapshot["alarms"]}

            status, issues, gaps = classify_service(
                service,
                alarms_by_name,
            )

        counts[status] += 1

        service_results.append(
            {
                "serviceId": service["serviceId"],
                "serviceName": service["serviceName"],
                "accountId": service["accountId"],
                "region": service["region"],
                "status": status,
                "activeIssues": issues,
                "monitoringGaps": gaps,
            }
        )

    total = len(services)

    summary = {
        "criticalServices": counts["critical"],
        "warningServices": counts["warning"],
        "affectedServices": (counts["critical"] + counts["warning"]),
        "monitoredServices": total,
        "unknownServices": counts["unknown"],
    }

    service_health = [
        {
            "status": status,
            "count": counts[status],
            "percentage": (round(counts[status] / total * 100, 2) if total else 0.0),
        }
        for status in CHART_ORDER
    ]

    if not services:
        overall_health = "unknown"
    else:
        overall_health = next(status for status in STATUS_ORDER if counts[status] > 0)

    if not required_scopes:
        data_status = "complete"
    elif successful_scopes == 0:
        data_status = "unavailable"
    elif successful_scopes < len(required_scopes):
        data_status = "partial"
    else:
        data_status = "complete"

    return {
        "overallHealth": overall_health,
        "dataStatus": data_status,
        "summary": summary,
        "serviceHealth": service_health,
        "coverage": {
            "failedRegions": sorted(failed_regions),
        },
        "services": service_results,
    }
