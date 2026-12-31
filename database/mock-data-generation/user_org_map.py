"""Generate and validate user-organization mock data for Issue #772."""

import csv
import random
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parents[1]
SOURCE_DIR = ROOT_DIR / "data-analytics" / "sql"

USERS_FILE = SOURCE_DIR / "users.csv"
ORGS_FILE = SOURCE_DIR / "organizations.csv"
OUTPUT_FILE = BASE_DIR / "user_org_map.csv"

FIELDS = [
    "user_id",
    "org_id",
    "user_role",
    "created_at",
    "last_updated_at",
]

ROLES = ("ADMIN", "STAFF", "VOLUNTEER")
SEED = 42
EMPTY_ORGS = 3


def load_ids(path, column):
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        ids = [row[column] for row in reader]

    if not ids or any(not value.strip() for value in ids):
        raise ValueError(f"Missing IDs in {path.name}")

    if len(ids) != len(set(ids)):
        raise ValueError(f"Duplicate IDs in {path.name}")

    return sorted(ids)


def generate_user_org_map(users, organizations):
    rng = random.Random(SEED)

    if len(users) < 5 or len(organizations) < EMPTY_ORGS + 2:
        raise ValueError("Insufficient source records")

    excluded = set(rng.sample(organizations, EMPTY_ORGS))
    active = [org for org in organizations if org not in excluded]

    shared_user = rng.choice(users)
    shared_orgs = set(rng.sample(active, 2))

    reference_date = datetime(
        2026, 1, 1, tzinfo=timezone.utc
    )

    rows = []

    for org_id in active:
        count = rng.randint(1, 5)

        if org_id in shared_orgs:
            candidates = [u for u in users if u != shared_user]
            representatives = [shared_user]
            representatives += rng.sample(candidates, count - 1)
        else:
            representatives = rng.sample(users, count)

        for user_id in representatives:
            created = reference_date + timedelta(
                days=rng.randint(0, 180),
                seconds=rng.randint(0, 86399),
            )

            updated = created + timedelta(
                days=rng.randint(0, 30),
                seconds=rng.randint(0, 86399),
            )

            rows.append({
                "user_id": user_id,
                "org_id": org_id,
                "user_role": rng.choice(ROLES),
                "created_at": created.isoformat(),
                "last_updated_at": updated.isoformat(),
            })

    return rows


def validate(rows, users, organizations):
    user_ids = set(users)
    org_ids = set(organizations)

    pairs = [(r["user_id"], r["org_id"]) for r in rows]

    assert len(pairs) == len(set(pairs)), "Duplicate mappings"
    print("PASS: No duplicate user-organization pairs")

    assert all(r["user_id"] in user_ids for r in rows)
    assert all(r["org_id"] in org_ids for r in rows)
    print("PASS: All foreign keys are valid")

    org_counts = Counter(r["org_id"] for r in rows)
    assert all(1 <= count <= 5 for count in org_counts.values())
    print("PASS: 1-5 representatives per mapped organization")

    empty = org_ids - set(org_counts)
    assert len(empty) == EMPTY_ORGS
    print(f"PASS: {len(empty)} organizations without representatives")

    user_counts = Counter(r["user_id"] for r in rows)
    shared = sum(count > 1 for count in user_counts.values())
    assert shared > 0
    print(f"PASS: {shared} users represent multiple organizations")

    assert all(r["user_role"] in ROLES for r in rows)
    print("PASS: Valid user roles")

    for row in rows:
        created = datetime.fromisoformat(row["created_at"])
        updated = datetime.fromisoformat(row["last_updated_at"])

        assert created.utcoffset() == timedelta(0)
        assert updated.utcoffset() == timedelta(0)
        assert created <= updated
        assert updated <= datetime.now(timezone.utc)

    print("PASS: Valid UTC timestamps and chronological order")

    print("\nDATA GENERATION SUMMARY")
    print(f"Source users: {len(users)}")
    print(f"Source organizations: {len(organizations)}")
    print(f"Organizations with representatives: {len(org_counts)}")
    print(f"Organizations without representatives: {len(empty)}")
    print(f"Unique representatives: {len(user_counts)}")
    print(f"Total mappings: {len(rows)}")
    print(f"Role distribution: {dict(Counter(r['user_role'] for r in rows))}")


def main():
    users = load_ids(USERS_FILE, "user_id")
    organizations = load_ids(ORGS_FILE, "org_id")

    rows = generate_user_org_map(users, organizations)
    validate(rows, users, organizations)

    with OUTPUT_FILE.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    with OUTPUT_FILE.open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        assert reader.fieldnames == FIELDS
        assert list(reader) == rows

    print(f"\nGenerated: {OUTPUT_FILE}")
    print("ALL VALIDATION TESTS PASSED")


if __name__ == "__main__":
    main()
