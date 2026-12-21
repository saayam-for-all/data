"""
Generate mock data for the `user_org_map` table.

Links existing users to existing organizations so the Organization
Representatives API can be developed and tested.

Source datasets (existing mock data):
    data-analytics/sql/users.csv          -> user_id
    data-analytics/sql/organizations.csv  -> org_id, created_at

Schema (database wiki, section 39 - user_org_map):
    user_id          VARCHAR(255)  PK, FK -> users(user_id)
    org_id           VARCHAR(255)  PK, FK -> organizations(org_id)
    user_role        VARCHAR(50)   e.g. ADMIN, STAFF, VOLUNTEER
    created_at       TIMESTAMP WITHOUT TIME ZONE (UTC)
    last_updated_at  TIMESTAMP WITHOUT TIME ZONE (UTC)

Rules:
    * Only user_id / org_id values that exist in the source datasets are used.
    * Each organization with representatives gets 1-5 of them.
    * A user can represent several organizations.
    * A few organizations are left without representatives (negative tests).
    * (user_id, org_id) pairs are unique.
    * created_at falls after the organization's created_at, and
      last_updated_at is never earlier than created_at. All times are UTC.

Run from this folder:
    python user_org_map.py
"""

import csv
import os
import random
from datetime import datetime, timedelta, timezone
from typing import Dict, List

SEED = 42
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
USERS_CSV = os.path.join(REPO_ROOT, "data-analytics", "sql", "users.csv")
ORGS_CSV = os.path.join(REPO_ROOT, "data-analytics", "sql", "organizations.csv")
OUTPUT_CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "user_org_map.csv")

TS_FORMAT = "%Y-%m-%d %H:%M:%S"
ORGS_WITHOUT_REPS = 5        # organizations left with no representatives
REP_POOL_SIZE = 60           # small pool so some users map to several orgs
MIN_MULTI_ORG_USERS = 5      # guarantee at least this many users in 2+ orgs
ACTIVE_USER_STATUS = "1"
# Generation "now": no timestamp is later than this (UTC).
NOW = datetime(2026, 12, 15, 0, 0, 0, tzinfo=timezone.utc)


def read_csv(path: str) -> List[Dict[str, str]]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def parse_ts(value: str) -> datetime:
    return datetime.strptime(value, TS_FORMAT).replace(tzinfo=timezone.utc)


def random_between(start: datetime, end: datetime) -> datetime:
    span = max(int((end - start).total_seconds()), 0)
    return start + timedelta(seconds=random.randint(0, span))


def load_user_ids() -> List[str]:
    users = read_csv(USERS_CSV)
    ids = sorted({
        u["user_id"].strip()
        for u in users
        if u["user_id"].strip() and u.get("user_status_id") == ACTIVE_USER_STATUS
    })
    if not ids:
        raise ValueError("No active users found in users.csv")
    return ids


def load_orgs() -> List[Dict[str, str]]:
    orgs = read_csv(ORGS_CSV)
    seen = set()
    result = []
    for o in orgs:
        org_id = o["org_id"].strip()
        if org_id and org_id not in seen:
            seen.add(org_id)
            result.append(o)
    return sorted(result, key=lambda o: o["org_id"])


def generate_user_org_map() -> List[Dict[str, str]]:
    random.seed(SEED)

    user_ids = load_user_ids()
    orgs = load_orgs()
    if len(orgs) <= ORGS_WITHOUT_REPS:
        raise ValueError("Not enough organizations to leave some without representatives")

    org_ids = [o["org_id"] for o in orgs]
    empty_orgs = set(random.sample(org_ids, ORGS_WITHOUT_REPS))
    rep_pool = random.sample(user_ids, min(REP_POOL_SIZE, len(user_ids)))

    # Users guaranteed to sit in more than one organization.
    multi_org_users = rep_pool[:MIN_MULTI_ORG_USERS]
    orgs_with_reps = [o for o in orgs if o["org_id"] not in empty_orgs]

    assignments: Dict[str, List[str]] = {}
    for org in orgs_with_reps:
        count = random.randint(1, 5)
        assignments[org["org_id"]] = random.sample(rep_pool, count)

    # Place each guaranteed multi-org user in at least two organizations,
    # without pushing any organization above 5 representatives.
    for user_id in multi_org_users:
        current = [oid for oid, reps in assignments.items() if user_id in reps]
        candidates = [oid for oid, reps in assignments.items()
                      if user_id not in reps and len(reps) < 5]
        random.shuffle(candidates)
        while len(current) < 2 and candidates:
            oid = candidates.pop()
            assignments[oid].append(user_id)
            current.append(oid)

    org_created = {o["org_id"]: parse_ts(o["created_at"]) for o in orgs}

    rows: List[Dict[str, str]] = []
    seen_pairs = set()
    for org_id in sorted(assignments):
        reps = assignments[org_id]
        for position, user_id in enumerate(reps):
            pair = (user_id, org_id)
            if pair in seen_pairs:
                continue
            seen_pairs.add(pair)

            # First representative is the organization's admin.
            if position == 0:
                role = "ADMIN"
            else:
                role = random.choices(["STAFF", "VOLUNTEER"], weights=[60, 40], k=1)[0]

            start = min(org_created[org_id] + timedelta(days=1), NOW)
            created_at = random_between(start, NOW - timedelta(days=1))
            if random.random() < 0.3:
                last_updated_at = created_at
            else:
                last_updated_at = random_between(created_at, NOW)

            rows.append({
                "user_id": user_id,
                "org_id": org_id,
                "user_role": role,
                "created_at": created_at.strftime(TS_FORMAT),
                "last_updated_at": last_updated_at.strftime(TS_FORMAT),
            })

    validate(rows, set(user_ids), set(org_ids), empty_orgs, org_created)
    return rows


def validate(rows, user_ids, org_ids, empty_orgs, org_created) -> None:
    pairs = [(r["user_id"], r["org_id"]) for r in rows]
    assert len(pairs) == len(set(pairs)), "duplicate (user_id, org_id) pairs"
    assert all(u in user_ids for u, _ in pairs), "unknown user_id"
    assert all(o in org_ids for _, o in pairs), "unknown org_id"

    per_org: Dict[str, int] = {}
    per_user: Dict[str, int] = {}
    for u, o in pairs:
        per_org[o] = per_org.get(o, 0) + 1
        per_user[u] = per_user.get(u, 0) + 1
    assert all(1 <= n <= 5 for n in per_org.values()), "org outside 1-5 reps"
    assert not (set(per_org) & empty_orgs), "empty org received reps"
    assert set(per_org) | empty_orgs == org_ids, "org missing from output"
    assert sum(1 for n in per_user.values() if n > 1) >= MIN_MULTI_ORG_USERS, \
        "not enough multi-org users"

    for r in rows:
        created = parse_ts(r["created_at"])
        updated = parse_ts(r["last_updated_at"])
        assert created >= org_created[r["org_id"]], "mapping predates org"
        assert created <= updated <= NOW, "bad timestamp order"


def write_csv(rows: List[Dict[str, str]]) -> None:
    fields = ["user_id", "org_id", "user_role", "created_at", "last_updated_at"]
    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    rows = generate_user_org_map()
    write_csv(rows)
    orgs_with_reps = len({r["org_id"] for r in rows})
    users = {}
    for r in rows:
        users[r["user_id"]] = users.get(r["user_id"], 0) + 1
    print(f"Generated {len(rows)} user_org_map rows -> {OUTPUT_CSV}")
    print(f"Organizations with representatives: {orgs_with_reps}")
    print(f"Distinct users: {len(users)}; users in 2+ orgs: "
          f"{sum(1 for n in users.values() if n > 1)}")


if __name__ == "__main__":
    main()
