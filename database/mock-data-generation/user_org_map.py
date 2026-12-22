import csv
import os
import random
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Sequence, Set, Tuple

from utils import write_csv

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DEFAULT_USERS_CSV = os.path.join(REPO_ROOT, "data-analytics", "sql", "users.csv")
DEFAULT_ORGS_CSV = os.path.join(REPO_ROOT, "data-analytics", "sql", "organizations.csv")
DEFAULT_OUTPUT_CSV = os.path.join(os.path.dirname(__file__), "user_org_map.csv")


def _load_ids(csv_path: str, id_column: str) -> List[str]:
    values: List[str] = []
    seen: Set[str] = set()
    with open(csv_path, newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        for row in reader:
            val = (row.get(id_column) or "").strip()
            if val and val not in seen:
                seen.add(val)
                values.append(val)
    if not values:
        raise ValueError(f"No valid '{id_column}' values found in {csv_path}")
    return values


def _format_utc_ts(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def generate_user_org_map(
    users_csv: str = DEFAULT_USERS_CSV,
    orgs_csv: str = DEFAULT_ORGS_CSV,
    min_reps: int = 1,
    max_reps: int = 5,
    unassigned_org_count: int = 5,
    seed: int = 42,
) -> List[Dict[str, str]]:
    """
    Generate rows for the user_org_map table using existing user_id and org_id values.

    Guarantees:
    - 1 to 5 representatives for most organizations (default)
    - A few organizations left with 0 representatives for negative testing
    - Users can be mapped to multiple organizations
    - No duplicate (user_id, org_id) pairs
    - Valid UTC created_at and last_updated_at with created_at <= last_updated_at
    """
    rng = random.Random(seed)
    user_ids = _load_ids(users_csv, "user_id")
    org_ids = _load_ids(orgs_csv, "org_id")

    # Reserve a small number of organizations with 0 representatives for negative testing
    unassigned_count = min(unassigned_org_count, max(1, len(org_ids) // 20))
    unassigned_orgs: Set[str] = set(rng.sample(org_ids, k=unassigned_count))

    # Bias weights so some users naturally appear across multiple organizations
    user_weights = [
        rng.uniform(0.2, 3.5) if i % 4 == 0 else rng.uniform(0.5, 1.5)
        for i in range(len(user_ids))
    ]

    seen_pairs: Set[Tuple[str, str]] = set()
    rows: List[Dict[str, str]] = []
    base_utc = datetime(2025, 1, 1, 0, 0, 0, tzinfo=timezone.utc)

    for org_idx, org_id in enumerate(org_ids):
        if org_id in unassigned_orgs:
            continue

        rep_count = rng.randint(min_reps, max_reps)
        rep_count = min(rep_count, len(user_ids))

        chosen_users: List[str] = []
        attempts = 0
        while len(chosen_users) < rep_count and attempts < rep_count * 10:
            candidate = rng.choices(user_ids, weights=user_weights, k=1)[0]
            pair = (candidate, org_id)
            if candidate not in chosen_users and pair not in seen_pairs:
                seen_pairs.add(pair)
                chosen_users.append(candidate)
            attempts += 1

        for rep_idx, user_id in enumerate(chosen_users):
            created_dt = base_utc + timedelta(
                days=org_idx * 2 + rng.randint(0, 30),
                hours=rng.randint(0, 23),
                minutes=rng.randint(0, 59),
                seconds=rng.randint(0, 59),
            )
            updated_dt = created_dt + timedelta(
                days=rng.randint(0, 45),
                hours=rng.randint(0, 23),
                minutes=rng.randint(0, 59),
                seconds=rng.randint(0, 59),
            )

            rows.append({
                "user_id": user_id,
                "org_id": org_id,
                "created_at": _format_utc_ts(created_dt),
                "last_updated_at": _format_utc_ts(updated_dt),
            })

    return rows


def main(output_csv: Optional[str] = None) -> None:
    rows = generate_user_org_map()
    target_path = output_csv or DEFAULT_OUTPUT_CSV
    write_csv(target_path, rows)
    print(f"Generated {len(rows)} user_org_map rows -> {target_path}")


if __name__ == "__main__":
    main()