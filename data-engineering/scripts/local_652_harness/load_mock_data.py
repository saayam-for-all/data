"""
Loads mock data for issue #652 testing: lookup rows, users, and 40 requests
spread across a window, plus one request whose req_status_id points at a
status row that doesn't exist -- to prove the LEFT JOIN keeps the row (with
a null label) rather than an INNER JOIN silently dropping it, which is
exactly what criterion 1 ("every request") requires and criterion 2
("label present") cannot both hold for in that one case.
"""
import datetime
import random

import psycopg2

random.seed(652)
conn = psycopg2.connect(host="localhost", port=55434, user="postgres", password="postgres", dbname="saayam652")
conn.autocommit = False
cur = conn.cursor()

cur.execute("INSERT INTO virginia_dev_saayam_rdbms.help_categories (cat_id, cat_name) VALUES "
            "('1', 'Housing'), ('2', 'Food'), ('3', 'Medical');")
cur.execute("INSERT INTO virginia_dev_saayam_rdbms.request_for (req_for) VALUES ('SELF'), ('OTHER');")
cur.execute("INSERT INTO virginia_dev_saayam_rdbms.request_isleadvol (req_islead) VALUES ('NO'), ('YES');")
cur.execute("INSERT INTO virginia_dev_saayam_rdbms.request_types (req_type) VALUES ('IN_PERSON'), ('REMOTE');")
cur.execute("INSERT INTO virginia_dev_saayam_rdbms.request_priorities (req_priority) VALUES "
            "('LOW'), ('MEDIUM'), ('HIGH'), ('CRITICAL');")
cur.execute("INSERT INTO virginia_dev_saayam_rdbms.request_statuses (req_status) VALUES "
            "('CREATED'), ('IN_PROGRESS'), ('RESOLVED');")

cur.execute("SELECT cat_id FROM virginia_dev_saayam_rdbms.help_categories ORDER BY cat_id;")
cat_ids = [r[0] for r in cur.fetchall()]
cur.execute("SELECT req_for_id FROM virginia_dev_saayam_rdbms.request_for ORDER BY req_for_id;")
for_ids = [r[0] for r in cur.fetchall()]
cur.execute("SELECT req_islead_id FROM virginia_dev_saayam_rdbms.request_isleadvol ORDER BY req_islead_id;")
islead_ids = [r[0] for r in cur.fetchall()]
cur.execute("SELECT req_type_id FROM virginia_dev_saayam_rdbms.request_types ORDER BY req_type_id;")
type_ids = [r[0] for r in cur.fetchall()]
cur.execute("SELECT req_priority_id FROM virginia_dev_saayam_rdbms.request_priorities ORDER BY req_priority_id;")
priority_ids = [r[0] for r in cur.fetchall()]
cur.execute("SELECT req_status_id FROM virginia_dev_saayam_rdbms.request_statuses ORDER BY req_status_id;")
status_ids = [r[0] for r in cur.fetchall()]

user_ids = [f"SID-{i:06d}" for i in range(15)]
for uid in user_ids:
    cur.execute("INSERT INTO public.users (user_id) VALUES (%s);", (uid,))

base_day = datetime.datetime(2026, 12, 1, 0, 0, 0)
rows = []
for i in range(40):
    ts = base_day + datetime.timedelta(hours=i * 2)
    rows.append((
        f"REQ-{i:06d}", random.choice(user_ids),
        None if random.random() < 0.3 else random.choice(user_ids),
        None if random.random() < 0.9 else random.choice(user_ids),
        random.choice(cat_ids), random.choice(for_ids), random.choice(islead_ids),
        random.choice(type_ids), random.choice(priority_ids), random.choice(status_ids),
        f"Subject {i}", f"Description {i}", None, None, None,
        f"POINT({-97 + i * 0.01} {33 + i * 0.01})", f"POINT({-97 + i * 0.01} {33 + i * 0.01})",
        random.random() < 0.05, random.random() < 0.5, ts, None, ts,
    ))

cur.executemany(
    """
    INSERT INTO public.requests (
        req_id, creator_id, beneficiary_id, lead_volunteer_id,
        req_cat_id, req_for_id, req_islead_id, req_type_id, req_priority_id, req_status_id,
        req_subj, req_desc, req_doc_link, audio_req_desc, deletion_reason,
        req_loc, created_loc, iscalamity, to_public, submission_date, serviced_date, last_updated_at
    ) VALUES (%s,%s,%s,%s, %s,%s,%s,%s,%s,%s, %s,%s,%s,%s,%s,
              ST_GeomFromText(%s, 4326), ST_GeomFromText(%s, 4326), %s,%s,%s,%s,%s)
    """,
    rows,
)

# the deliberately-broken lookup reference: drop the status FK just long
# enough to insert one row pointing at a status id that was never created.
cur.execute("""
    SELECT conname FROM pg_constraint
    WHERE conrelid = 'public.requests'::regclass
      AND confrelid = 'virginia_dev_saayam_rdbms.request_statuses'::regclass;
""")
fk_name = cur.fetchone()[0]
cur.execute(f"ALTER TABLE public.requests DROP CONSTRAINT {fk_name};")

broken_ts = base_day + datetime.timedelta(hours=41 * 2)
cur.execute(
    """
    INSERT INTO public.requests (
        req_id, creator_id, beneficiary_id, lead_volunteer_id,
        req_cat_id, req_for_id, req_islead_id, req_type_id, req_priority_id, req_status_id,
        req_subj, req_desc, req_doc_link, audio_req_desc, deletion_reason,
        req_loc, created_loc, iscalamity, to_public, submission_date, serviced_date, last_updated_at
    ) VALUES (%s,%s,%s,%s, %s,%s,%s,%s,%s,%s, %s,%s,%s,%s,%s, %s,%s,%s,%s,%s,%s,%s)
    """,
    (
        "REQ-BROKENSTATUS", user_ids[0], None, None,
        cat_ids[0], for_ids[0], islead_ids[0], type_ids[0], priority_ids[0], 999999,
        "Broken status reference", "req_status_id points at a status row that was never created",
        None, None, None, None, None, False, False, broken_ts, None, broken_ts,
    ),
)
cur.execute(f"""
    ALTER TABLE public.requests ADD CONSTRAINT {fk_name}
    FOREIGN KEY (req_status_id) REFERENCES virginia_dev_saayam_rdbms.request_statuses(req_status_id)
    NOT VALID;
""")

cur.execute("INSERT INTO archive.requests_backup_config (config_id, s3_bucket, s3_region, s3_prefix, kms_key_id, enabled) "
            "VALUES (true, 'local-fake-backup-bucket', 'local', 'backup', NULL, true);")

conn.commit()
print("loaded 40 normal requests + 1 broken-status-reference request")
cur.close()
conn.close()
