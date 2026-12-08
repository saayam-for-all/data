import logging

import boto3
from botocore.exceptions import BotoCoreError, ClientError

logger = logging.getLogger(__name__)

ALARM_TYPES = {
    "MetricAlarm": "MetricAlarms",
    "CompositeAlarm": "CompositeAlarms",
    "LogAlarm": "LogAlarms",
}


def fetch_alarms(region, session=None):
    """
    Retrieve current CloudWatch alarm states for one region.

    Returns:
        {
            "region": str,
            "alarms": list,
            "success": bool,
            "error": str | None
        }

    No alarms and a failed request are different outcomes.
    """
    alarms = []

    try:
        session = session or boto3.Session()

        client = session.client(
            "cloudwatch",
            region_name=region,
        )

        paginator = client.get_paginator("describe_alarms")

        for alarm_type, response_key in ALARM_TYPES.items():
            pages = paginator.paginate(AlarmTypes=[alarm_type])

            for page in pages:
                for alarm in page.get(response_key, []):
                    alarms.append(
                        {
                            "name": alarm.get("AlarmName"),
                            "arn": alarm.get("AlarmArn"),
                            "state": alarm.get("StateValue"),
                            "stateChangedAt": alarm.get("StateTransitionedTimestamp"),
                            "region": region,
                            "type": alarm_type,
                        }
                    )

        return {
            "region": region,
            "alarms": alarms,
            "success": True,
            "error": None,
        }

    except (ClientError, BotoCoreError) as error:
        logger.warning(
            "CloudWatch retrieval failed in %s: %s",
            region,
            type(error).__name__,
        )

        return {
            "region": region,
            "alarms": [],
            "success": False,
            "error": type(error).__name__,
        }
