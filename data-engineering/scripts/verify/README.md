# Archive verification

`verify_archive.py` checks that a backup export object matches the source
database for the same window (issues #586 and #652).

It rebuilds the expected file from the raw tables and lookup tables. It does
not re-run the exporter's SQL.

```
source ~/saayam.env   # or export PG* / AWS credentials
python3 verify_archive.py
python3 verify_archive.py --key backup/requests/ingest_date=.../file.csv.gz
```
