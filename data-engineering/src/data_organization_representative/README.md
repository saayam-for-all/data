# Organization Representatives API (issue #773)

`data_Organization_representative` returns the users mapped to an organization, with
their contact details. Handler: `lambda_function.lambda_handler`.

Request: `{"org_id": "ORG-001"}`, as an API Gateway body or a direct invocation.

| Status | When | Body |
|---|---|---|
| 200 | Valid `org_id` | `org_id`, `total_representatives`, `representatives` |
| 400 | `org_id` missing, not a string or badly formed; invalid JSON | `{"error": "..."}` |
| 500 | Database or unexpected failure (details are only logged) | `{"error": "Internal server error"}` |

- `body` is a JSON string, as API Gateway requires and the other Lambdas return.
- An unknown organization and one with no representatives both return an empty list.
- Blank address parts are skipped. An address with no parts is `null`, as are a missing
  email or phone number.
- `user_role` is in the issue's reference query but not in its expected response, so it
  is not returned.

## Run locally

From `data-engineering/`, unit tests need no database:

```bash
python -m pytest tests/test_data_organization_representative.py -v
```

To include the integration tests, start the seeded database. The values below are the
local defaults from `.env.example` and `docker-compose.yml`.

```bash
docker compose -f infrastructure/docker-compose.yml up -d db
export DB_HOST=localhost DB_PORT=5432 DB_NAME=saayam DB_USER=postgres DB_PASSWORD=password
RUN_DB_TESTS=1 python -m pytest tests/test_data_organization_representative.py -v
```

Postgres only runs the seed files on an empty volume. If yours already exists, load it once:

```bash
docker compose -f infrastructure/docker-compose.yml exec -T db \
  psql -U postgres -d saayam < infrastructure/db/init/002_organization_representatives.sql
```

Sample payloads are in `tests/fixtures/data_organization_representative/sample_payloads.json`.

On AWS, leave `DB_HOST` unset and the credentials are read from SSM.
