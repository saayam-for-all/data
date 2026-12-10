-- Local test schema. Mirrors virginia_dev_saayam_rdbms for issue #652.
-- PostGIS is not required: geometry is stubbed as text and ST_AsText is a
-- pass-through so the production query text stays unchanged.
--
-- Lookup FKs on requests are intentionally omitted so a broken req_cat_id can
-- be inserted for the LEFT JOIN survival check.

CREATE SCHEMA IF NOT EXISTS virginia_dev_saayam_rdbms;
SET search_path TO virginia_dev_saayam_rdbms, public;

CREATE DOMAIN public.geometry AS text;
CREATE OR REPLACE FUNCTION public.st_astext(text) RETURNS text AS $$ SELECT $1 $$ LANGUAGE sql IMMUTABLE;

CREATE TABLE help_categories (
    cat_id varchar(50) PRIMARY KEY, cat_name varchar(100) NOT NULL,
    cat_desc varchar(150) NOT NULL, last_updated_at timestamp(6) DEFAULT (now() AT TIME ZONE 'UTC'));
CREATE TABLE request_for (
    req_for_id integer PRIMARY KEY, req_for varchar(25) NOT NULL,
    req_for_desc varchar(125), last_updated_at timestamp(6) DEFAULT (now() AT TIME ZONE 'UTC'));
CREATE TABLE request_isleadvol (
    req_islead_id integer PRIMARY KEY, req_islead varchar(15) NOT NULL,
    req_islead_desc varchar(100), last_updated_at timestamp(6) DEFAULT (now() AT TIME ZONE 'UTC'));
CREATE TABLE request_types (
    req_type_id integer PRIMARY KEY, req_type varchar(25),
    req_type_desc varchar(125), last_updated_at timestamp(6) DEFAULT (now() AT TIME ZONE 'UTC'));
CREATE TABLE request_priorities (
    req_priority_id integer PRIMARY KEY, req_priority varchar(25) NOT NULL,
    req_priority_desc varchar(125), last_updated_at timestamp(6) DEFAULT (now() AT TIME ZONE 'UTC'));
CREATE TABLE request_statuses (
    req_status_id integer PRIMARY KEY, req_status varchar(25) NOT NULL,
    req_status_desc varchar(125), last_updated_at timestamp(6) DEFAULT (now() AT TIME ZONE 'UTC'));
CREATE TABLE users (
    user_id varchar(255) PRIMARY KEY, last_updated_at timestamp(6) DEFAULT (now() AT TIME ZONE 'UTC'));

CREATE TABLE requests (
    req_id varchar(255) PRIMARY KEY,
    creator_id varchar(255) NOT NULL REFERENCES users(user_id),
    beneficiary_id varchar(255) REFERENCES users(user_id),
    lead_volunteer_id varchar(255) REFERENCES users(user_id),
    req_cat_id varchar(50) NOT NULL,
    req_for_id integer NOT NULL,
    req_islead_id integer NOT NULL,
    req_type_id integer NOT NULL,
    req_priority_id integer NOT NULL,
    req_status_id integer NOT NULL,
    req_subj varchar(125) NOT NULL, req_desc varchar(255) NOT NULL,
    req_doc_link text, audio_req_desc varchar(255), deletion_reason text,
    req_loc public.geometry, created_loc public.geometry,
    iscalamity boolean, to_public boolean DEFAULT false,
    submission_date timestamp, serviced_date timestamp,
    last_updated_at timestamp(6) DEFAULT (now() AT TIME ZONE 'UTC'));

CREATE TABLE archive_watermark (
    source_table varchar(100) NOT NULL, stream varchar(50) NOT NULL,
    last_value_at timestamp(6), last_run_at timestamp(6),
    PRIMARY KEY (source_table, stream));
CREATE TABLE archive_run_log (
    run_id bigserial PRIMARY KEY, invocation_id varchar(100), source_table varchar(100),
    stream varchar(50), started_at timestamp(6), finished_at timestamp(6),
    range_from timestamp(6), range_to timestamp(6), s3_key varchar(500),
    source_rows bigint, rows_written bigint, bytes_written bigint,
    columns_dropped integer, columns_masked integer, status varchar(30),
    error_message text, triggered_by varchar(50));

INSERT INTO request_for VALUES (0,'SELF','For themselves'),(1,'OTHER','For someone else');
INSERT INTO request_isleadvol VALUES (0,'NO','Not lead'),(1,'YES','Is lead');
INSERT INTO request_types VALUES (0,'IN_PERSON','In person'),(1,'REMOTE','Remote');
INSERT INTO request_priorities VALUES (0,'LOW',''),(1,'MEDIUM',''),(2,'HIGH',''),(3,'CRITICAL','');
INSERT INTO request_statuses VALUES (0,'CREATED',''),(1,'MATCHING_VOLUNTEER',''),(2,'IN_PROGRESS',''),
  (3,'RESOLVED',''),(4,'CANCELLED',''),(5,'DELETED',''),(6,'RATED_BY_REQUESTER','');
INSERT INTO help_categories VALUES ('1','Food','Food help'),('1.3','Groceries','Grocery help'),('2','Housing','Housing help');
INSERT INTO users (user_id) SELECT 'SID-00-000-000-000-000-' || lpad(g::text,3,'0') FROM generate_series(1,20) g;

INSERT INTO archive_watermark (source_table, stream, last_value_at)
VALUES ('requests', 'backup', NULL);

-- Normal rows, including a null lead_volunteer_id and two rows sharing a timestamp.
INSERT INTO requests (
    req_id, creator_id, beneficiary_id, lead_volunteer_id,
    req_cat_id, req_for_id, req_islead_id, req_type_id, req_priority_id, req_status_id,
    req_subj, req_desc, req_loc, created_loc, iscalamity, to_public,
    submission_date, last_updated_at
) VALUES
('REQ-000001', 'SID-00-000-000-000-000-001', 'SID-00-000-000-000-000-002', NULL,
 '1', 0, 0, 0, 1, 3,
 'Help with groceries', 'Need a short trip to the store.',
 'POINT(-122.036349 37.3688301)', 'POINT(-122.036349 37.3688301)',
 false, true, '2026-01-01 10:00:00', '2026-01-02 12:00:00'),
('REQ-000002', 'SID-00-000-000-000-000-003', 'SID-00-000-000-000-000-004', 'SID-00-000-000-000-000-005',
 '2', 1, 1, 1, 2, 2,
 'Housing referral', 'Looking for temporary housing options.',
 'POINT(-74.006 40.7128)', NULL,
 false, true, '2026-01-01 11:00:00', '2026-01-02 12:00:00'),
-- Broken category reference: no matching help_categories row.
('REQ-000003', 'SID-00-000-000-000-000-006', 'SID-00-000-000-000-000-007', NULL,
 'MISSING-CAT', 0, 0, 0, 0, 0,
 'Broken category', 'Category id points at nothing.',
 NULL, NULL,
 false, false, '2026-01-03 09:00:00', '2026-01-03 09:30:00');
