# Organization representatives API (#773)

`lambda_function.lambda_handler` accepts a direct event or an API Gateway event
whose `body` is a JSON string. The required field is `org_id`.

Sample event:

```json
{"body": "{\"org_id\":\"ORG-001\"}"}
```

The response has `statusCode`, JSON `body`, and headers. A successful body is:

```json
{
  "org_id": "ORG-001",
  "total_representatives": 1,
  "representatives": [
    {
      "user_id": "SID-001",
      "full_name": "John Smith",
      "address": "123 Main Street, San Ramon, 94583",
      "email": "john@example.com",
      "contact_number": "+1-925-555-0101"
    }
  ]
}
```

An organization without mapped users returns `representatives: []` and
`total_representatives: 0`. Invalid or missing `org_id` returns HTTP 400.
Database failures return HTTP 500 and are logged without exposing credentials.
Missing address parts are skipped; if every part is absent, `address` is `""`.

For PostgreSQL, set `DB_HOST`, `DB_NAME`, `DB_USER`, and `DB_PASSWORD` in the
runtime environment. Optional settings are `DB_PORT` (default `5432`) and
`DB_SSLMODE` (default `require`). Never commit a credentials file. The database
user needs read access to `users` and `user_org_map`.

For local testing, set `SQLITE_DB_PATH` to a SQLite database containing those
two tables with the columns selected by the query. This setting takes precedence
over the PostgreSQL settings. The test suite creates and seeds a temporary
SQLite database automatically:

```sh
cd data-engineering
python -m pytest tests/test_organization_representative.py -q
```

The tests cover two organization IDs, an unknown ID, duplicate mappings,
missing address fields, missing/invalid input, parameter binding, and database
failure. AWS deployment is separate from this local implementation.
