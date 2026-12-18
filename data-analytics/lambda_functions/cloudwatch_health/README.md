# CloudWatch Infrastructure Health API

Related issue: #622

## Overview

AWS Lambda handler that retrieves live CloudWatch alarm states and generates a structured infrastructure health summary for the Infrastructure Analytics dashboard.

The handler uses Boto3 to retrieve alarms and classifies monitored services as Healthy, Warning, Critical, or Unknown.

## Current Monitoring Scope

Environment: `dev`  
AWS Region: `us-east-1`

| Service | Monitoring |
|---|---|
| API Gateway (`request-microservice-api`, stage `dev`) | 5XX error rate and P95 latency |
| Lambda (`createRequest`, version `14`) | Error rate and throttles |
| RDS (`saayam-dev-rds`) | CPU utilization, database connections, and free storage |

Fourteen CloudWatch alarms are configured across three services: seven Warning and seven Critical.

Additional services and environments require corresponding CloudWatch alarms and configuration mappings.

## Configuration

Service-to-alarm mappings are defined in `service_config.json`.

Each monitored service specifies its service ID, name, AWS account, region, and required CloudWatch alarms.

Alarm definitions include severity, description, and logical issue identifiers used for deduplication.

Configuration is validated before processing.

## Health Classification

Service status follows this precedence:

**Critical > Warning > Unknown > Healthy**

- **Critical:** At least one configured critical alarm is in `ALARM`.
- **Warning:** At least one warning alarm is in `ALARM`, with no active critical alarm.
- **Unknown:** Required monitoring is missing, unavailable, or reports `INSUFFICIENT_DATA`, with no higher-priority active alarm.
- **Healthy:** All required monitoring is available and no configured alarm indicates a problem.

Monitoring gaps remain visible even when Critical or Warning takes precedence.

## API Response

The Lambda returns JSON containing:

| Field | Description |
|---|---|
| `environment` | Requested environment |
| `observedAt` | UTC observation timestamp |
| `dataStatus` | `complete`, `partial`, or `unavailable` |
| `overallHealth` | Aggregated infrastructure status |
| `summary` | Service counts and critical issue count |
| `serviceHealth` | Counts and percentages for dashboard visualization |
| `issues` | Active alarms and monitoring gaps |
| `coverage` | Failed regions and missing alarm count |

The frontend can use the response for infrastructure summary cards, service-health visualization, and issues requiring attention.

## Testing

Run from the repository root:

```powershell
python -m pytest data-analytics/lambda_functions/cloudwatch_health/tests -v
```

The current implementation has 38 passing automated tests covering alarm retrieval, health classification, aggregation, issue handling, configuration validation, and Lambda responses.

Live CloudWatch retrieval and the Healthy-state API response were validated against all 14 development alarms across three services.

## Integration Notes

The current configuration supports the `dev` environment.

The original API contract specifies a production default. Production monitoring requires separate approved service-to-alarm mappings.

The Lambda produces an API Gateway-compatible response. Deployment, API Gateway integration, and frontend consumption are handled through the team's review and integration workflow.

The deployment package must preserve the `cloudwatch_health` Python package, with the handler configured as:

`cloudwatch_health.lambda_function.lambda_handler`

The Lambda execution role requires permission to read CloudWatch alarms and identify its AWS account, including `cloudwatch:DescribeAlarms` and `sts:GetCallerIdentity`.

The endpoint should retrieve current alarm states on each invocation. Frontend polling is expected to occur every 30 seconds.

## Known Limitations

- Only API Gateway, createRequest Lambda version 14, and RDS development alarms are currently configured. Lambda alarm mappings must be reviewed if the monitored function version changes.
- Production monitoring is not configured.
- Live testing has confirmed the Healthy path; abnormal alarm states are covered through mocked tests.
- AWS Lambda deployment and API Gateway integration have not yet been verified.
