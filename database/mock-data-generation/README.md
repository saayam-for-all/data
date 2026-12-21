# Mock Data Generation

The scripts generate CSV files for the following tables:

- `volunteer_applications`
- `user_skills`
- `user_org_map`

# Scripts Overview

## generate_mock_data.py

Main script responsible for generating mock data.

Responsibilities:

- Calls table-specific data generation scripts
- Maintains relationships between tables
- Writes generated data to CSV files 

Run this script to generate all mock data.

---

## volunteer_applications.py

Generates synthetic data for the **volunteer_applications** table.

Fields include:

- `user_id`
- `terms_and_conditions`
- `terms_accepted_at`
- `govt_id_path`
- `skill_codes` (JSON array)
- `availability` (JSON object)
- `current_page`
- `application_status`
- `is_completed`
- `created_at`
- `last_updated_at`

Each row represents a volunteer application.

---

## user_skills.py

Generates data for the **user_skills** table.

This table is derived from the `skill_codes` field in `volunteer_applications`.

For each skill associated with a volunteer, a row is created.

Because volunteers may have multiple skills, this table can contain **more than 100 rows**.

---

## utils.py

Contains shared helper functions used across scripts.

Includes:

- Category ID constants
- Availability options
- Random data generators
- JSON formatting helpers
- Timestamp formatting
- CSV writing utility functions
- Random seed setup

This keeps the code modular and reusable.

---

# Output Files

After running the generator script, CSV files will be created 

Generated files:

### volunteer_applications.csv

Contains **100 volunteer application records**.

### user_skills.csv

Contains skill mappings for volunteers based on `skill_codes`.

Each skill produces a separate row.

---

# How to Run the Scripts

Open terminal in VS Code and run: python generate_mock_data.py

---

# What Happens When the Script Runs

The script will:

1. Generate **100 volunteer applications**
2. Assign **multiple skills per volunteer**
3. Create matching rows in `user_skills`
4. Maintain table relationships
5. Creates CSV files`


---

# user_org_map

`user_org_map.py` generates `user_org_map.csv`, which links existing users to existing
organizations for the Organization Representatives API.

Run from this folder: `python user_org_map.py`

- **Sources:** `user_id` from `data-analytics/sql/users.csv` (active users only) and
  `org_id` / `created_at` from `data-analytics/sql/organizations.csv`.
- **Columns:** `user_id`, `org_id`, `user_role` (`ADMIN`, `STAFF`, `VOLUNTEER`),
  `created_at`, `last_updated_at` (UTC, `YYYY-MM-DD HH:MM:SS`).
- **Rules:**
  - 1–5 representatives per organization; the first one is the `ADMIN`.
  - Users can belong to several organizations (reps are drawn from a pool of 60 users).
  - 5 organizations are left without representatives for negative testing
    (with seed 42: `ORG00002`, `ORG00008`, `ORG00015`, `ORG00016`, `ORG00018`).
  - No duplicate `(user_id, org_id)` pairs.
  - `created_at` is after the organization's `created_at`; `last_updated_at` is never before `created_at`.
- The script checks all of these rules before writing the CSV. A fixed seed (42) keeps the output reproducible.
