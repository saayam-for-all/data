"""Issue #652: the full fidelity backup copy exported from Postgres to S3.

These tests extract the export query out of `001_requests_s3_archive.sql` and
**run it**, against a SQLite copy of the schema in #573's `saayam_schema.sql`.
Running the shipped text rather than a paraphrase of it is the point: there is
no second copy of the query to drift away from the one that deploys.

Why SQLite and not Postgres: `CONTRIBUTING.md` says contributors get neither
database nor S3 access, so a committed test cannot assume either. SQLite gives
the two things the acceptance criteria actually turn on - real LEFT versus INNER
join semantics, and real join fan-out. What it cannot run is the plpgsql around
the query, so the S3 key layout, the bucket guard and the watermark rules are
checked against the migration text instead. Each test below says which it is.

Foreign keys are deliberately left unenforced, which is SQLite's default. The
live schema declares all nine, and criterion 1 can only be demonstrated by a
row the live constraint forbids: a request whose category matches nothing.
"""
from datetime import date, timedelta
from pathlib import Path
import csv
import io
import json
import re
import sqlite3

import pytest


ARCHIVE_DIR = Path(__file__).resolve().parents[1] / "infrastructure" / "db" / "requests_s3_archive"
MIGRATION_SQL = (ARCHIVE_DIR / "001_requests_s3_archive.sql").read_text(encoding="utf-8")
IAM_POLICY = json.loads(
    (ARCHIVE_DIR / "iam_policy_requests_s3_archive.json").read_text(encoding="utf-8")
)


# --------------------------------------------------------------------------- #
# The 22 columns of public.requests, in the ordinal order #573's DDL declares
# them, followed by the six readable labels criterion 2 asks for.
# --------------------------------------------------------------------------- #

REQUESTS_COLUMNS = (
    "req_id",
    "creator_id",
    "beneficiary_id",
    "lead_volunteer_id",
    "req_cat_id",
    "req_for_id",
    "req_islead_id",
    "req_type_id",
    "req_priority_id",
    "req_status_id",
    "req_subj",
    "req_desc",
    "req_doc_link",
    "audio_req_desc",
    "deletion_reason",
    "req_loc",
    "created_loc",
    "iscalamity",
    "to_public",
    "submission_date",
    "serviced_date",
    "last_updated_at",
)

LOOKUP_LABELS = (
    "cat_name",
    "req_for",
    "req_islead",
    "req_type",
    "req_priority",
    "req_status",
)

EXPECTED_HEADER = REQUESTS_COLUMNS + LOOKUP_LABELS

# The six joined references, as (id column, label column).
JOINED_REFERENCES = (
    ("req_cat_id", "cat_name"),
    ("req_for_id", "req_for"),
    ("req_islead_id", "req_islead"),
    ("req_type_id", "req_type"),
    ("req_priority_id", "req_priority"),
    ("req_status_id", "req_status"),
)

# Criterion 3: exported as-is, `users` is not joined.
USER_ID_COLUMNS = ("creator_id", "beneficiary_id", "lead_volunteer_id")


# --------------------------------------------------------------------------- #
# Pulling the query out of the migration
# --------------------------------------------------------------------------- #

PLACEHOLDERS = ("{window_start}", "{window_end}", "{partition_start}", "{partition_end}")


def extract_template():
    """The export query, verbatim, from between the migration's $template$ tags."""
    match = re.search(r"\$template\$(.*?)\$template\$", MIGRATION_SQL, re.DOTALL)
    assert match, "001_requests_s3_archive.sql has no $template$ block to test"
    return match.group(1).strip()


TEMPLATE = extract_template()


def to_sqlite(template):
    """Rewrite the shipped query for SQLite, changing nothing that is under test.

    Two substitutions only: the schema qualifier, which SQLite has no concept
    of, and the four named placeholders, which become positional parameters.
    The column list, the joins, the comparison operators and the ORDER BY - the
    parts the criteria are about - are executed exactly as written.
    """
    sql = template.replace("public.", "")
    for name in PLACEHOLDERS:
        sql = sql.replace(name, "?")
    assert "{" not in sql, "a placeholder in the template is not in PLACEHOLDERS"
    return sql


# --------------------------------------------------------------------------- #
# The fixture
# --------------------------------------------------------------------------- #

FIXTURE_SCHEMA = """
CREATE TABLE help_categories (
    cat_id          TEXT PRIMARY KEY,
    cat_name        TEXT NOT NULL,
    cat_desc        TEXT NOT NULL,
    last_updated_at TEXT
);

-- Present so the fan-out test below can join through it. The export must not.
CREATE TABLE help_categories_map (
    parent_id       TEXT REFERENCES help_categories(cat_id),
    child_id        TEXT PRIMARY KEY REFERENCES help_categories(cat_id),
    last_updated_at TEXT
);

CREATE TABLE request_for (
    req_for_id      INTEGER PRIMARY KEY,
    req_for         TEXT NOT NULL,
    req_for_desc    TEXT,
    last_updated_at TEXT
);

CREATE TABLE request_isleadvol (
    req_islead_id   INTEGER PRIMARY KEY,
    req_islead      TEXT NOT NULL,
    req_islead_desc TEXT,
    last_updated_at TEXT
);

CREATE TABLE request_types (
    req_type_id     INTEGER PRIMARY KEY,
    req_type        TEXT,
    req_type_desc   TEXT,
    last_updated_at TEXT
);

CREATE TABLE request_priorities (
    req_priority_id   INTEGER PRIMARY KEY,
    req_priority      TEXT NOT NULL,
    req_priority_desc TEXT,
    last_updated_at   TEXT
);

CREATE TABLE request_statuses (
    req_status_id   INTEGER PRIMARY KEY,
    req_status      TEXT NOT NULL,
    req_status_desc TEXT,
    last_updated_at TEXT
);

-- Key column only, as upstream. Declared so that a test asserting the export
-- does not touch it is asserting something real.
CREATE TABLE users (
    user_id         TEXT PRIMARY KEY,
    last_updated_at TEXT
);

CREATE TABLE requests (
    req_id            TEXT PRIMARY KEY,
    creator_id        TEXT NOT NULL REFERENCES users(user_id),
    beneficiary_id    TEXT REFERENCES users(user_id),
    lead_volunteer_id TEXT REFERENCES users(user_id),
    req_cat_id        TEXT NOT NULL REFERENCES help_categories(cat_id),
    req_for_id        INTEGER NOT NULL REFERENCES request_for(req_for_id),
    req_islead_id     INTEGER NOT NULL REFERENCES request_isleadvol(req_islead_id),
    req_type_id       INTEGER NOT NULL REFERENCES request_types(req_type_id),
    req_priority_id   INTEGER NOT NULL REFERENCES request_priorities(req_priority_id),
    req_status_id     INTEGER NOT NULL REFERENCES request_statuses(req_status_id),
    req_subj          TEXT NOT NULL,
    req_desc          TEXT NOT NULL,
    req_doc_link      TEXT,
    audio_req_desc    TEXT,
    deletion_reason   TEXT,
    req_loc           TEXT,
    created_loc       TEXT,
    iscalamity        INTEGER,
    to_public         INTEGER DEFAULT 0,
    submission_date   TEXT,
    serviced_date     TEXT,
    last_updated_at   TEXT
);
"""

# Lookup values are the real ones from database/lookup_tables/*.csv and #573's
# DDL comments. Nothing here invents lookup data.
LOOKUP_ROWS = {
    "help_categories": [
        ("1", "FOOD_AND_ESSENTIALS", "FOOD_AND_ESSENTIALS_DESC", None),
        ("1.1", "GROCERIES", "GROCERIES_DESC", None),
        ("1.2", "MEALS", "MEALS_DESC", None),
        ("2", "HEALTHCARE", "HEALTHCARE_DESC", None),
    ],
    "help_categories_map": [
        ("1", "1.1", None),
        ("1", "1.2", None),
    ],
    "request_for": [
        (0, "SELF", "For personal benefits of the individual", None),
        (1, "OTHER", "User is filing a request for others.", None),
    ],
    "request_isleadvol": [
        (0, "NO", "Contributes under the direction of the lead", None),
        (1, "YES", "The main point of contact", None),
    ],
    "request_types": [
        (0, "IN_PERSON", "Help requires a volunteer to be physically present", None),
        (1, "REMOTE", "Help does not require the person to be there physically", None),
    ],
    "request_priorities": [
        (0, "LOW", "not urgent/time sensitive", None),
        (3, "CRITICAL", "immediate attention", None),
    ],
    "request_statuses": [
        (0, "CREATED", "Submitted and awaiting initial review", None),
        (3, "RESOLVED", "The request has been resolved", None),
    ],
    "users": [
        ("SID-00-000-000-000-000-001", None),
        ("SID-00-000-000-000-000-002", None),
        ("SID-00-000-000-000-000-003", None),
    ],
}

WINDOW_START = "2026-11-01 00:00:00.000000"
WINDOW_END = "2026-11-03 00:00:00.000000"

NASTY_DESC = 'Needs food, water\nand a "ride" to the clinic'

# One row per awkward case. Timestamps are the canonical microsecond form, in
# which lexical order equals chronological order, so the window comparison
# behaves as it does against Postgres timestamp(6).
REQUEST_ROWS = [
    # Exactly on the lower bound: the window is left-exclusive, so excluded.
    dict(req_id="REQ-000-000-000-0001", last_updated_at="2026-11-01 00:00:00.000000"),
    # Two rows sharing one timestamp to the microsecond, so ORDER BY has a tie
    # to break on req_id.
    dict(req_id="REQ-000-000-000-0003", last_updated_at="2026-11-01 09:00:00.000000"),
    dict(req_id="REQ-000-000-000-0002", last_updated_at="2026-11-01 09:00:00.000000",
         beneficiary_id=None, lead_volunteer_id=None),
    # The row the live foreign key forbids: a category that matches nothing.
    dict(req_id="REQ-000-000-000-0004", last_updated_at="2026-11-01 14:30:00.123456",
         req_cat_id="NO-SUCH-CATEGORY"),
    # Second partition day, and the CSV quoting case.
    dict(req_id="REQ-000-000-000-0005", last_updated_at="2026-11-02 08:00:00.000000",
         req_desc=NASTY_DESC),
    # Exactly on the upper bound: the window is right-inclusive, so included.
    dict(req_id="REQ-000-000-000-0006", last_updated_at="2026-11-03 00:00:00.000000"),
    # Outside the window entirely.
    dict(req_id="REQ-000-000-000-0007", last_updated_at="2026-12-01 00:00:00.000000"),
]


def request_row(**overrides):
    row = dict(
        req_id="REQ-000-000-000-0000",
        creator_id="SID-00-000-000-000-000-001",
        beneficiary_id="SID-00-000-000-000-000-002",
        lead_volunteer_id="SID-00-000-000-000-000-003",
        req_cat_id="1",
        req_for_id=0,
        req_islead_id=1,
        req_type_id=0,
        req_priority_id=3,
        req_status_id=0,
        req_subj="Food assistance",
        req_desc="Needs groceries for the week",
        req_doc_link=None,
        audio_req_desc=None,
        deletion_reason=None,
        req_loc="0101000020E6100000CBB9AA4149825EC0D9CEF753E3C44440",
        created_loc=None,
        iscalamity=0,
        to_public=0,
        submission_date="2026-10-30 12:00:00.000000",
        serviced_date=None,
        last_updated_at="2026-11-01 09:00:00.000000",
    )
    row.update(overrides)
    assert set(row) == set(REQUESTS_COLUMNS), "fixture row does not match the schema"
    return row


@pytest.fixture
def db():
    """A SQLite copy of the schema, seeded with the awkward rows."""
    connection = sqlite3.connect(":memory:")
    connection.executescript(FIXTURE_SCHEMA)

    for table, rows in LOOKUP_ROWS.items():
        placeholders = ", ".join("?" * len(rows[0]))
        connection.executemany(f"INSERT INTO {table} VALUES ({placeholders})", rows)

    columns = ", ".join(REQUESTS_COLUMNS)
    placeholders = ", ".join("?" * len(REQUESTS_COLUMNS))
    connection.executemany(
        f"INSERT INTO requests ({columns}) VALUES ({placeholders})",
        [tuple(request_row(**spec)[c] for c in REQUESTS_COLUMNS) for spec in REQUEST_ROWS],
    )
    connection.commit()
    try:
        yield connection
    finally:
        connection.close()


# --------------------------------------------------------------------------- #
# Running the export the way the migration does
# --------------------------------------------------------------------------- #

def partition_days(connection, window_start, window_end):
    """The partition days the migration's generate_series loop would visit.

    It runs from date_trunc('day', min(last_updated_at)) to
    date_trunc('day', max(...)) over the window, so this mirrors that rather
    than guessing at the days.
    """
    bounds = connection.execute(
        "SELECT min(last_updated_at), max(last_updated_at) FROM requests "
        "WHERE last_updated_at > ? AND last_updated_at <= ?",
        (window_start, window_end),
    ).fetchone()
    if bounds[0] is None:
        return []

    first, last = date.fromisoformat(bounds[0][:10]), date.fromisoformat(bounds[1][:10])
    days, day = [], first
    while day <= last:
        days.append(day)
        day += timedelta(days=1)
    return days


def export_partition(connection, day, window_start, window_end, template=None):
    """One partition file's worth of rows, plus the header the CSV would carry."""
    sql = to_sqlite(TEMPLATE if template is None else template)
    cursor = connection.execute(
        sql,
        (
            window_start,
            window_end,
            f"{day.isoformat()} 00:00:00.000000",
            f"{(day + timedelta(days=1)).isoformat()} 00:00:00.000000",
        ),
    )
    header = tuple(description[0] for description in cursor.description)
    return header, cursor.fetchall()


def export_window(connection, window_start=WINDOW_START, window_end=WINDOW_END, template=None):
    """Every partition of one window, as the migration's loop would write them."""
    files = {}
    for day in partition_days(connection, window_start, window_end):
        header, rows = export_partition(connection, day, window_start, window_end, template)
        if rows:
            files[day.isoformat()] = (header, rows)
    return files


def source_count(connection, window_start=WINDOW_START, window_end=WINDOW_END):
    """What the migration compares the uploaded row count against."""
    return connection.execute(
        "SELECT count(*) FROM requests WHERE last_updated_at > ? AND last_updated_at <= ?",
        (window_start, window_end),
    ).fetchone()[0]


def to_csv(header, rows):
    """The bytes aws_s3.query_export_to_s3 would write, for FORMAT CSV HEADER TRUE."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(header)
    writer.writerows([["" if value is None else value for value in row] for row in rows])
    return buffer.getvalue().encode("utf-8")


def column(header, name):
    return header.index(name)


def row_by_id(header, rows, req_id):
    index = column(header, "req_id")
    matches = [row for row in rows if row[index] == req_id]
    assert len(matches) == 1, f"expected exactly one {req_id}, got {len(matches)}"
    return matches[0]


def all_rows(files):
    collected = []
    for _, (header, rows) in sorted(files.items()):
        collected.extend(rows)
    return collected


# --------------------------------------------------------------------------- #
# Criterion 1: every request, six lookups, LEFT JOIN
# --------------------------------------------------------------------------- #

def test_export_joins_the_six_lookup_tables_with_left_join():
    joins = re.findall(r"(LEFT JOIN|INNER JOIN|RIGHT JOIN|JOIN)\s+public\.(\w+)", TEMPLATE)
    assert [table for _, table in joins] == [
        "help_categories",
        "request_for",
        "request_isleadvol",
        "request_types",
        "request_priorities",
        "request_statuses",
    ]
    assert {kind for kind, _ in joins} == {"LEFT JOIN"}


def test_left_join_keeps_a_request_whose_category_matches_nothing(db):
    """The failure criterion 1 exists to prevent, demonstrated rather than argued."""
    files = export_window(db)
    header, rows = files["2026-11-01"]
    orphan = row_by_id(header, rows, "REQ-000-000-000-0004")

    assert orphan[column(header, "req_cat_id")] == "NO-SUCH-CATEGORY"
    assert orphan[column(header, "cat_name")] is None
    # Everything else about the row survived; only the unresolvable label is null.
    assert orphan[column(header, "req_status")] == "CREATED"


def test_an_inner_join_would_have_dropped_that_request(db):
    """What the LEFT JOIN is worth, measured.

    All six references are NOT NULL and FK-enforced upstream, so LEFT and INNER
    return the same rows against conforming data and swapping them looks
    harmless. This fixture is the only place the difference is visible, which is
    exactly why the fixture holds a row the live constraint forbids.
    """
    inner = export_window(db, template=TEMPLATE.replace("LEFT JOIN", "INNER JOIN"))
    inner_ids = {row[0] for row in all_rows(inner)}
    left_ids = {row[0] for row in all_rows(export_window(db))}

    assert left_ids - inner_ids == {"REQ-000-000-000-0004"}


def test_template_does_not_join_through_help_categories_map():
    assert "help_categories_map" not in TEMPLATE


def test_joining_through_help_categories_map_inflates_the_row_count(db):
    """Pins the fan-out the direct join to help_categories avoids.

    #573's DDL says help_categories_map is the category tree and not a join
    table for requests. Going through it emits one row per child category, so
    the count no longer matches the source and the backup silently duplicates
    requests.
    """
    through_map = TEMPLATE.replace(
        "LEFT JOIN public.help_categories    hc  ON hc.cat_id          = r.req_cat_id",
        "LEFT JOIN public.help_categories_map m  ON m.parent_id        = r.req_cat_id\n"
        "LEFT JOIN public.help_categories    hc  ON hc.cat_id          = m.child_id",
    )
    assert "help_categories_map" in through_map, "the fan-out mutation did not apply"

    inflated = len(all_rows(export_window(db, template=through_map)))
    assert inflated > source_count(db)


# --------------------------------------------------------------------------- #
# Criterion 2: identifier and readable label, for each joined reference
# --------------------------------------------------------------------------- #

def test_export_header_is_every_source_column_then_the_six_labels(db):
    files = export_window(db)
    assert files, "the fixture window produced no files to check"
    for _, (header, _) in files.items():
        assert header == EXPECTED_HEADER


def test_header_has_no_duplicate_column_names(db):
    """All seven tables have a last_updated_at; only the request's is selected.

    Two identically named columns would be accepted by COPY and would break
    every reader of the file afterwards.
    """
    header, _ = next(iter(export_window(db).values()))
    assert len(header) == len(set(header))
    assert header.count("last_updated_at") == 1


@pytest.mark.parametrize("id_column,label_column", JOINED_REFERENCES)
def test_each_joined_reference_exports_both_id_and_label(db, id_column, label_column):
    header, rows = export_window(db)["2026-11-01"]
    row = row_by_id(header, rows, "REQ-000-000-000-0003")

    assert row[column(header, id_column)] is not None
    assert row[column(header, label_column)] is not None


def test_labels_carry_the_lookup_value_not_a_restatement_of_the_id(db):
    header, rows = export_window(db)["2026-11-01"]
    row = row_by_id(header, rows, "REQ-000-000-000-0003")

    assert row[column(header, "cat_name")] == "FOOD_AND_ESSENTIALS"
    assert row[column(header, "req_for")] == "SELF"
    assert row[column(header, "req_islead")] == "YES"
    assert row[column(header, "req_type")] == "IN_PERSON"
    assert row[column(header, "req_priority")] == "CRITICAL"
    assert row[column(header, "req_status")] == "CREATED"


# --------------------------------------------------------------------------- #
# Criterion 3: user ids as-is, users not joined
# --------------------------------------------------------------------------- #

def test_users_is_not_joined():
    assert not re.search(r"JOIN\s+public\.users\b", TEMPLATE)
    assert not re.search(r"\busers\b", TEMPLATE)


def test_user_id_columns_are_exported_unchanged(db):
    header, rows = export_window(db)["2026-11-01"]
    row = row_by_id(header, rows, "REQ-000-000-000-0003")
    expected = request_row()

    for name in USER_ID_COLUMNS:
        assert row[column(header, name)] == expected[name]


def test_null_user_ids_survive_as_null(db):
    """218 of 221 dev requests have a null lead_volunteer_id, per #573."""
    header, rows = export_window(db)["2026-11-01"]
    row = row_by_id(header, rows, "REQ-000-000-000-0002")

    assert row[column(header, "beneficiary_id")] is None
    assert row[column(header, "lead_volunteer_id")] is None
    assert row[column(header, "creator_id")] is not None


# --------------------------------------------------------------------------- #
# Criterion 4: row count in the file matches the source count for the window
# --------------------------------------------------------------------------- #

def test_exported_row_count_matches_the_source_count(db):
    assert len(all_rows(export_window(db))) == source_count(db)


def test_every_source_row_appears_exactly_once(db):
    ids = [row[0] for row in all_rows(export_window(db))]
    assert len(ids) == len(set(ids))
    assert set(ids) == {
        row[0]
        for row in db.execute(
            "SELECT req_id FROM requests WHERE last_updated_at > ? AND last_updated_at <= ?",
            (WINDOW_START, WINDOW_END),
        )
    }


def test_window_excludes_its_lower_bound_and_includes_its_upper(db):
    """The migration's window is (start, end], so a boundary row belongs to
    exactly one window and is neither double-archived nor dropped."""
    ids = {row[0] for row in all_rows(export_window(db))}

    assert "REQ-000-000-000-0001" not in ids   # exactly at window_start
    assert "REQ-000-000-000-0006" in ids       # exactly at window_end
    assert "REQ-000-000-000-0007" not in ids   # outside entirely


def test_partitions_do_not_overlap(db):
    """A row in two partition files would be counted twice and stored twice."""
    files = export_window(db)
    seen = set()
    for _, (_, rows) in files.items():
        ids = {row[0] for row in rows}
        assert not (ids & seen)
        seen |= ids


# --------------------------------------------------------------------------- #
# Criterion 5: re-running the same window produces the same file
# --------------------------------------------------------------------------- #

def test_rerunning_the_same_window_produces_identical_bytes(db):
    """The content half of criterion 5, executed."""
    first = {day: to_csv(*content) for day, content in export_window(db).items()}
    second = {day: to_csv(*content) for day, content in export_window(db).items()}

    assert first == second
    assert all(payload for payload in first.values())


def test_export_is_ordered_deterministically(db):
    """Without an ORDER BY, row order is unspecified and a re-run can differ
    byte for byte while holding the same rows."""
    assert re.search(
        r"ORDER BY\s+r\.last_updated_at\s*,\s*r\.req_id", TEMPLATE
    ), "the export query must order by (last_updated_at, req_id)"

    header, rows = export_window(db)["2026-11-01"]
    keys = [(row[column(header, "last_updated_at")], row[column(header, "req_id")]) for row in rows]
    assert keys == sorted(keys)
    # The two rows sharing a timestamp to the microsecond break on req_id, so
    # the ordering is total rather than merely sorted.
    tied = [req_id for updated_at, req_id in keys if updated_at == "2026-11-01 09:00:00.000000"]
    assert tied == ["REQ-000-000-000-0002", "REQ-000-000-000-0003"]


def test_s3_key_is_derived_from_the_window_not_from_the_run():
    """Static. The key is built in plpgsql, which SQLite cannot execute.

    Before #652 the key carried `run_id=<run_id>`, so every re-run wrote a
    second object: the duplicate criterion 5 forbids.
    """
    signature = re.search(
        r"CREATE OR REPLACE FUNCTION archive\.requests_backup_s3_key\((.*?)\)",
        MIGRATION_SQL,
        re.DOTALL,
    )
    assert signature, "archive.requests_backup_s3_key is missing"
    assert "run_id" not in signature.group(1)

    body = re.search(
        r"FUNCTION archive\.requests_backup_s3_key\(.*?AS \$fn\$(.*?)\$fn\$;",
        MIGRATION_SQL,
        re.DOTALL,
    ).group(1)
    assert "window=" in body
    assert "run_id" not in body

    assignment = re.search(r"v_s3_key := (.*?);", MIGRATION_SQL, re.DOTALL).group(1)
    assert "archive.requests_backup_s3_key" in assignment
    assert "v_run_id" not in assignment


def test_the_window_segment_distinguishes_windows_that_share_a_partition_day():
    """Static, and the reason the segment cannot simply be dropped.

    Two windows routinely cover the same partition day. With no window in the
    key the later one overwrites the earlier one's file and the earlier rows are
    gone for good, which is worse than the duplicate it would be fixing.
    """
    body = re.search(
        r"FUNCTION archive\.requests_backup_s3_key\(.*?AS \$fn\$(.*?)\$fn\$;",
        MIGRATION_SQL,
        re.DOTALL,
    ).group(1)

    assert "requests_backup_window_token(p_window_start)" in body
    assert "requests_backup_window_token(p_window_end)" in body


def test_a_window_can_be_named_so_that_it_can_be_rerun():
    """Static. Without an explicit start, the window came only from the
    watermark, which had already moved past it - so the same window could never
    be re-run at all."""
    assert "p_watermark_start timestamp without time zone DEFAULT NULL" in MIGRATION_SQL
    assert "v_explicit_window boolean := p_watermark_start IS NOT NULL" in MIGRATION_SQL


def test_an_explicit_rerun_does_not_move_the_watermark():
    """Static. Moving it backwards re-archives everything after the window;
    moving it forwards skips rows that were never exported."""
    advance = re.search(
        r"(IF NOT v_explicit_window THEN\s*\n\s*UPDATE archive\.requests_s3_watermark.*?END IF;)",
        MIGRATION_SQL,
        re.DOTALL,
    )
    assert advance, "the watermark advance must be guarded by NOT v_explicit_window"
    assert "last_successful_watermark = v_watermark_end" in advance.group(1)


# --------------------------------------------------------------------------- #
# Criterion 6: writes to the backup bucket only
# --------------------------------------------------------------------------- #

def test_export_refuses_any_bucket_but_the_configured_one():
    """Static. The configured bucket is the backup bucket, so refusing every
    other argument leaves no call that can reach a different one."""
    assert "IF p_s3_bucket <> v_backup_bucket THEN" in MIGRATION_SQL
    assert "requests backup export refuses bucket" in MIGRATION_SQL
    assert "archive.requests_s3_config is not configured" in MIGRATION_SQL


def test_iam_policy_writes_to_one_bucket_and_cannot_read_or_delete():
    """A write-only grant on a single bucket. No GetObject keeps the stakeholder
    stage (#653) from being wired to the database role by accident, and no
    DeleteObject means nothing in this pipeline can remove an archived file."""
    actions, buckets = set(), set()
    for statement in IAM_POLICY["Statement"]:
        assert statement["Effect"] == "Allow"
        action = statement["Action"]
        actions.update([action] if isinstance(action, str) else action)
        resource = statement["Resource"]
        for arn in [resource] if isinstance(resource, str) else resource:
            if arn.startswith("arn:aws:s3:::"):
                buckets.add(arn[len("arn:aws:s3:::"):].split("/")[0])

    assert len(buckets) == 1, f"the export must write to one bucket, found {buckets}"
    assert not {action for action in actions if action.startswith("s3:Get")}
    assert not {action for action in actions if action.startswith("s3:Delete")}
    assert "s3:PutObject" in actions


# --------------------------------------------------------------------------- #
# The completeness guard
# --------------------------------------------------------------------------- #

def select_list(template):
    """The part of the query the guard scans, split as the migration splits it."""
    return template.split("FROM public.requests")[0]


def missing_source_columns(template, columns=REQUESTS_COLUMNS):
    """The guard's check, in Python.

    Mirrors the SQL deliberately: a word-bounded match, so `r.req_desc` cannot
    satisfy itself from inside a hypothetical `r.req_description`, and only over
    the select list, so a column left in a join condition but dropped from the
    output does not count as present.
    """
    scanned = select_list(template)
    return tuple(
        name for name in columns
        if not re.search(r"\br\." + re.escape(name) + r"\b", scanned)
    )


def test_export_is_missing_no_source_column():
    assert missing_source_columns(TEMPLATE) == ()


def test_the_guard_notices_a_dropped_column():
    """Without this, the next ALTER TABLE ... ADD COLUMN would be left out of
    every backup silently - and #652 says anything missing here is gone for
    good. data-analytics/sql/requests.csv is already a column behind the DDL."""
    dropped = TEMPLATE.replace("    r.created_loc,\n", "")
    assert missing_source_columns(dropped) == ("created_loc",)


def test_the_guard_is_not_satisfied_by_a_join_condition_alone():
    """A column dropped from the select list but still named in a join is
    absent from the file. Scanning the whole query would call that complete."""
    dropped = TEMPLATE.replace("    r.req_cat_id,\n", "")
    assert "r.req_cat_id" in dropped          # still present, in the join
    assert missing_source_columns(dropped) == ("req_cat_id",)


def test_the_sql_guard_scans_the_same_text_this_mirror_does():
    """Static, and it is what keeps the two honest.

    `missing_source_columns` above re-implements the guard so its behaviour can
    be executed; plpgsql cannot run here. That mirror is only evidence about the
    shipped guard while both scan the select list with a word-bounded match, so
    both halves are pinned rather than assumed.
    """
    guard = re.search(
        r"FUNCTION archive\.assert_requests_backup_columns_complete\(\).*?AS \$fn\$(.*?)\$fn\$;",
        MIGRATION_SQL,
        re.DOTALL,
    )
    assert guard, "archive.assert_requests_backup_columns_complete is missing"
    body = guard.group(1)

    assert "split_part(" in body
    assert "'FROM public.requests'" in body
    assert r"'\mr\.' || c.column_name || '\M'" in body
    assert "v_select_list !~" in body


def test_the_guard_runs_before_anything_is_uploaded():
    guard = MIGRATION_SQL.index("PERFORM archive.assert_requests_backup_columns_complete()")
    upload = MIGRATION_SQL.index("FROM aws_s3.query_export_to_s3(")
    assert guard < upload


def test_the_guard_reports_the_columns_it_is_missing():
    assert "requests backup export is missing source column(s): %" in MIGRATION_SQL
    assert "string_agg(c.column_name" in MIGRATION_SQL


# --------------------------------------------------------------------------- #
# Nothing is modified, masked or dropped
# --------------------------------------------------------------------------- #

def test_csv_round_trips_a_description_holding_a_newline_comma_and_quote(db):
    header, rows = export_window(db)["2026-11-02"]
    payload = to_csv(header, rows)

    read_back = list(csv.reader(io.StringIO(payload.decode("utf-8"))))
    assert tuple(read_back[0]) == EXPECTED_HEADER
    assert read_back[1][column(header, "req_desc")] == NASTY_DESC


def test_location_columns_are_exported_unmodified(db):
    """#652 says nothing is dropped; Task 3 (#578) owns the readable form and is
    still open. ST_AsText would also discard the SRID from the copy of record."""
    assert not re.search(r"ST_As(Text|EWKT|Binary)", TEMPLATE, re.IGNORECASE)

    header, rows = export_window(db)["2026-11-01"]
    row = row_by_id(header, rows, "REQ-000-000-000-0003")
    assert row[column(header, "req_loc")] == request_row()["req_loc"]


def test_free_text_is_not_masked_or_hashed(db):
    """The backup is the unmasked copy by design. #585 and #653 own
    de-identification, downstream of this file."""
    assert not re.search(r"\b(md5|sha256|digest|regexp_replace|encode)\s*\(", TEMPLATE, re.IGNORECASE)

    header, rows = export_window(db)["2026-11-01"]
    row = row_by_id(header, rows, "REQ-000-000-000-0003")
    assert row[column(header, "req_desc")] == request_row()["req_desc"]
    assert row[column(header, "req_subj")] == request_row()["req_subj"]


def test_export_reads_the_source_table_and_nothing_else():
    """#416 is a copy, not a move: the only statement touching requests is a
    SELECT. Matched as statements rather than as words, because
    `last_updated_at` contains the substring `updated`."""
    assert TEMPLATE.upper().startswith("SELECT")

    for statement in (
        r"INSERT\s+INTO",
        r"UPDATE\s+\w",
        r"DELETE\s+FROM",
        r"TRUNCATE\b",
        r"MERGE\s+INTO",
        r"\bINTO\b",
    ):
        assert not re.search(statement, TEMPLATE, re.IGNORECASE), statement
