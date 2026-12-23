# Organization Representatives API

AWS Lambda `data_Organization_representative` (Issue #773). Given an `org_id`, it returns the users mapped to that organization in `user_org_map`, with contact details from `users`.

Handler: `lambda_function.lambda_handler`

## Behavior

- `org_id` is required and must be a non-empty string (surrounding whitespace is trimmed, maximum 255 characters). Matching is exact and case-sensitive.
- One parameterized query joins `user_org_map` to `users` with an `INNER JOIN` on `user_id`, filtered by `org_id`. Mappings whose user no longer exists are ignored.
- Each user appears once, even if mapped more than once. `total_representatives` is the deduplicated count.
- Representatives are sorted by `full_name` (case-insensitive, missing names last), then `user_id`.
- `address` joins `addr_ln1`, `addr_ln2`, `addr_ln3`, `city_name` and `zip_code` with `", "`, skipping NULL and blank parts. It is `null` when every part is empty. Blank names, emails and phone numbers are returned as `null`.
- Only `user_id`, `full_name`, `address`, `email` and `contact_number` are returned. No other user columns (such as `user_role`, `gender` or `dob`) are selected.

## Requests

The handler accepts a direct invocation or an API Gateway proxy event (`body` as a JSON string, optionally base64-encoded). See `sample_events.json` for more payloads.

```json
{"org_id": "ORG-001"}
```

```json
{"body": "{\"org_id\": \"ORG-001\"}"}
```

## Responses

Like the other Lambdas in this repository, `body` is a JSON **string** for API Gateway proxy integration. It is shown decoded below.

```json
{
  "statusCode": 200,
  "headers": {"Content-Type": "application/json", "Access-Control-Allow-Origin": "*"},
  "body": {
    "org_id": "ORG-001",
    "total_representatives": 2,
    "representatives": [
      {
        "user_id": "SID-00-000-000-000-000-001",
        "full_name": "John Smith",
        "address": "123 Main Street, San Ramon, 94583",
        "email": "john@example.com",
        "contact_number": "+1-925-555-0101"
      },
      {
        "user_id": "SID-00-000-000-000-000-002",
        "full_name": "Sarah Johnson",
        "address": "456 Park Avenue, Dublin, 94568",
        "email": "sarah@example.com",
        "contact_number": "+1-925-555-0102"
      }
    ]
  }
}
```

| Status | When | Body |
| --- | --- | --- |
| 200 | Success, including organizations with no representatives | `{"org_id": ..., "total_representatives": 0, "representatives": []}` when empty |
| 400 | Missing, blank, non-string or over-long `org_id`; malformed body | `{"error": "org_id is required"}` (message describes the problem) |
| 500 | Missing configuration, connection or query failure | `{"error": "Internal server error"}` (details are never returned) |

## Configuration

| Variable | Required | Default | Purpose |
| --- | --- | --- | --- |
| `DB_HOST` | yes | | PostgreSQL host |
| `DB_NAME` | yes | | Database name |
| `DB_USER` | yes | | Database user (read-only access is enough) |
| `DB_PASSWORD` | yes | | Database password |
| `DB_PORT` | no | `5432` | Port |
| `DB_SCHEMA` | no | `virginia_dev_saayam_rdbms` | Schema containing both tables (letters, digits and `_` only) |
| `DB_SSLMODE` | no | `require` | libpq `sslmode`; use `disable` for a local cluster without TLS |
| `DB_CONNECT_TIMEOUT` | no | `10` | Connection timeout in seconds |

Never commit real credentials. The connection is opened per request in a read-only session and always closed.

Logs contain only the `org_id`, result counts, error classes and PostgreSQL SQLSTATE codes. They never contain contact details, credentials, SQL text or driver error messages.

## Deployment prerequisites

Deployment is handled separately and is not part of Issue #773.

- **Authentication and authorization:** the handler does not authenticate callers, consistent with the other Lambdas here. Before deployment, API Gateway must authenticate every caller (for example with a Cognito or Lambda authorizer) and restrict who may read an organization's representatives. Without that, anyone who can reach the endpoint can read names, addresses, emails and phone numbers.
- **Dependencies:** the only third-party dependency is `psycopg2`. Following the convention in `saayam-org-aggregator/requirements.txt`, compiled packages come from a Lambda Layer, so attach a psycopg2 layer built for the function's runtime and architecture. Locally it is installed from `data-engineering/requirements.txt`.
- **Runtime:** Python 3.10 or later (the deploy workflow builds with 3.10).
- **Network and database:** the function needs network access to the database and a user with `SELECT` on `user_org_map` and `users`.
- **Naming:** `.github/workflows/deploy-lambda.yml` deploys only `saayam-org-*` folders automatically, so this folder is not deployed on merge.

## Testing

Run from `data-engineering/`:

```bash
# Unit tests (no database needed)
python -m pytest tests/test_organization_representatives.py -v

# PostgreSQL integration tests: create a throwaway local cluster seeded with
# tests/fixtures/organization_representatives_seed.sql, then delete it.
# Requires PostgreSQL binaries on PATH or in PG_BIN.
RUN_PG_INTEGRATION=1 python -m pytest tests/test_organization_representatives_integration.py -v
```

To call the handler by hand against synthetic data (never point this at a shared database):

```bash
PG_BIN=/opt/homebrew/opt/postgresql@16/bin   # adjust for your install
$PG_BIN/initdb -D /tmp/reps-pg -A trust -U reps --no-locale -E UTF8
$PG_BIN/pg_ctl -D /tmp/reps-pg -o "-p 55432 -c listen_addresses=127.0.0.1" -l /tmp/reps-pg.log -w start
$PG_BIN/createdb -h 127.0.0.1 -p 55432 -U reps reps
$PG_BIN/psql -h 127.0.0.1 -p 55432 -U reps -d reps -v ON_ERROR_STOP=1 -f tests/fixtures/organization_representatives_seed.sql

# DB_PASSWORD must be set, but trust authentication ignores its value.
export DB_HOST=127.0.0.1 DB_PORT=55432 DB_NAME=reps DB_USER=reps DB_PASSWORD=unused DB_SSLMODE=disable
python -c 'import json; from src.organization_representatives.lambda_function import lambda_handler; print(json.dumps(lambda_handler({"org_id": "ORG-001"}, None), indent=2))'

$PG_BIN/pg_ctl -D /tmp/reps-pg -m fast stop && rm -rf /tmp/reps-pg /tmp/reps-pg.log
```

Synthetic organizations in the seed file: `ORG-001` (the issue example), `ORG-002` (NULL and blank fields, a name tie and a missing name), `ORG-DUP` (duplicate mappings) and `ORG-ORPHAN` (mapping to a missing user).
