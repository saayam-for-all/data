# Issue #652 - Full-Fidelity Requests Backup Validation

## Validation results

Date: December 14, 2026

| Test category | Passed |
|---|---:|
| Functional and transaction checks | 19 |
| Verifier helper checks | 22 |
| End-to-end verifier checks | 12 |
| Snapshot consistency checks | 3 |
| Real PostGIS geometry checks | 6 |
| Python 3.12 integration checks | 7 |
| Total | 69 |

Seven subsequent targeted regression checks also passed.
Repeated scenarios are not counted as additional independent checks.

## Environment

- Python 3.13.2 for local functional testing
- Python 3.12.16 for Lambda integration testing
- PostgreSQL 16
- PostGIS 3.5.2
- Mocked AWS S3
- Synthetic request records

## Verified behavior

- All six lookup mappings preserved.
- Original reference and user identifiers retained.
- Source and exported row counts matched.
- No columns masked or dropped.
- SQL NULL and empty strings preserved independently.
- Both geometry columns restored exactly using EWKB.
- Deterministic object keys and compressed bytes for unchanged data.
- Failed uploads preserve the watermark.
- Row count mismatches prevent upload.
- Transaction recovery after run-log insertion failure.
- Complete original watermark state restored during regression testing.

## Outstanding limitations

- Production AWS permissions and bucket policies remain unverified.
- Incremental post-upload commit recovery requires further design.
- Historical source changes may affect replay and verification.
- Initially absent watermark regression coverage remains pending.
- Production-scale memory and concurrency require evaluation.
- Prerequisite task completion requires team confirmation.
- Some integration and helper checks were executed as inline scripts
  and are not yet retained as standalone automated tests.

Issue #416 infrastructure was intentionally left unchanged.

This report records local validation, not production deployment approval.
