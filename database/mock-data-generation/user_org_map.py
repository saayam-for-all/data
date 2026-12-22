"""Generate representative mappings from data-analytics/mock-data-generation.

Run from the repository root:
    python database/mock-data-generation/user_org_map.py

Load the fixture with the same source users and organizations. PostgreSQL
stores these UTC timestamps without a timezone suffix.
"""

import csv
from datetime import datetime, timedelta
from pathlib import Path
from random import Random

OUTPUT_PATH = Path(__file__).resolve().with_suffix(".csv")
SOURCE_DIR = OUTPUT_PATH.parents[2] / "data-analytics" / "mock-data-generation"
FIELDS = ("user_id", "org_id", "user_role", "created_at", "last_updated_at")
SEED = 772
ORGS_WITHOUT_REPRESENTATIVES = 5


def generate_mappings() -> list[dict[str, str]]:
    """Sample unique users per organization and allow users to represent several."""
    rng = Random(SEED)
    with (SOURCE_DIR / "users.csv").open(encoding="utf-8", newline="") as source:
        user_ids = sorted({row["user_id"] for row in csv.DictReader(source)})

    with (SOURCE_DIR / "organizations.csv").open(encoding="utf-8", newline="") as source:
        organizations = {
            row["org_id"]: datetime.fromisoformat(row["created_at"])
            for row in csv.DictReader(source)
        }

    empty_orgs = set(rng.sample(sorted(organizations), ORGS_WITHOUT_REPRESENTATIVES))
    mappings = []
    for org_id in sorted(organizations.keys() - empty_orgs):
        representatives = rng.sample(user_ids, rng.randint(1, 5))
        for index, user_id in enumerate(representatives):
            created_at = organizations[org_id] + timedelta(hours=rng.randrange(7 * 24))
            updated_at = created_at + timedelta(hours=rng.randrange(30 * 24))
            role = "ADMIN" if index == 0 else rng.choice(("STAFF", "VOLUNTEER"))
            mappings.append({
                "user_id": user_id,
                "org_id": org_id,
                "user_role": role,
                "created_at": created_at.isoformat(sep=" ", timespec="seconds"),
                "last_updated_at": updated_at.isoformat(sep=" ", timespec="seconds"),
            })
    return mappings


def main() -> None:
    """Write the fixture using the table's column order and UTC timestamps."""
    mappings = generate_mappings()
    with OUTPUT_PATH.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(mappings)
    print(f"Generated {len(mappings)} mappings in {OUTPUT_PATH.name}")


if __name__ == "__main__":
    main()
