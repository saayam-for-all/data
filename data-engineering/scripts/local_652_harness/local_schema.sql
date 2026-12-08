-- Local reproduction for issue #652 testing.
--
-- Table placement intentionally matches lambda_function.py's own choice:
-- requests lives in public (matching the deployed, already-verified #416
-- archive pipeline's own SQL), the six lookup tables live under
-- virginia_dev_saayam_rdbms (matching the #573 FK-mapping audit). See the
-- header comment in lambda_function.py for why these two sources disagree
-- and why this picks one half from each rather than being uniform.

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE SCHEMA IF NOT EXISTS virginia_dev_saayam_rdbms;

CREATE TABLE virginia_dev_saayam_rdbms.help_categories (
    cat_id   varchar(50) PRIMARY KEY,
    cat_name varchar(100) NOT NULL
);

CREATE TABLE virginia_dev_saayam_rdbms.request_for (
    req_for_id serial PRIMARY KEY,
    req_for    varchar(25) NOT NULL
);

CREATE TABLE virginia_dev_saayam_rdbms.request_isleadvol (
    req_islead_id serial PRIMARY KEY,
    req_islead    varchar(15) NOT NULL
);

CREATE TABLE virginia_dev_saayam_rdbms.request_types (
    req_type_id serial PRIMARY KEY,
    req_type    varchar(25)
);

CREATE TABLE virginia_dev_saayam_rdbms.request_priorities (
    req_priority_id serial PRIMARY KEY,
    req_priority    varchar(25) NOT NULL
);

CREATE TABLE virginia_dev_saayam_rdbms.request_statuses (
    req_status_id serial PRIMARY KEY,
    req_status    varchar(25) NOT NULL
);

CREATE TABLE public.users (
    user_id varchar(255) PRIMARY KEY
);

CREATE TABLE public.requests (
    req_id             varchar(255) PRIMARY KEY,
    creator_id         varchar(255) NOT NULL REFERENCES public.users(user_id),
    beneficiary_id     varchar(255) REFERENCES public.users(user_id),
    lead_volunteer_id  varchar(255) REFERENCES public.users(user_id),
    req_cat_id         varchar(50)  NOT NULL REFERENCES virginia_dev_saayam_rdbms.help_categories(cat_id),
    req_for_id         integer      NOT NULL REFERENCES virginia_dev_saayam_rdbms.request_for(req_for_id),
    req_islead_id      integer      NOT NULL REFERENCES virginia_dev_saayam_rdbms.request_isleadvol(req_islead_id),
    req_type_id        integer      NOT NULL REFERENCES virginia_dev_saayam_rdbms.request_types(req_type_id),
    req_priority_id    integer      NOT NULL REFERENCES virginia_dev_saayam_rdbms.request_priorities(req_priority_id),
    req_status_id      integer      NOT NULL REFERENCES virginia_dev_saayam_rdbms.request_statuses(req_status_id),
    req_subj           varchar(125) NOT NULL,
    req_desc           varchar(255) NOT NULL,
    req_doc_link       text,
    audio_req_desc     varchar(255),
    deletion_reason    text,
    req_loc            geometry(Point,4326),
    created_loc        geometry(Point,4326),
    iscalamity         boolean,
    to_public          boolean DEFAULT false,
    submission_date    timestamp,
    serviced_date      timestamp,
    last_updated_at    timestamp(6) DEFAULT (now() AT TIME ZONE 'UTC')
);

CREATE SCHEMA IF NOT EXISTS archive;

CREATE TABLE archive.requests_backup_watermark (
    watermark_id               boolean PRIMARY KEY DEFAULT true,
    last_successful_watermark timestamp without time zone NOT NULL DEFAULT '-infinity'::timestamp,
    last_successful_run_id    bigint,
    updated_at                 timestamp with time zone NOT NULL DEFAULT clock_timestamp(),
    CONSTRAINT requests_backup_watermark_singleton CHECK (watermark_id)
);
INSERT INTO archive.requests_backup_watermark (watermark_id) VALUES (true);

CREATE TABLE archive.requests_backup_runs (
    run_id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    started_at         timestamp with time zone NOT NULL DEFAULT clock_timestamp(),
    finished_at        timestamp with time zone,
    status             text NOT NULL CHECK (status IN ('running', 'success', 'failed')),
    watermark_start    timestamp without time zone NOT NULL,
    watermark_end      timestamp without time zone NOT NULL,
    s3_bucket          text NOT NULL,
    s3_key             text,
    source_row_count   bigint NOT NULL DEFAULT 0,
    uploaded_row_count bigint NOT NULL DEFAULT 0,
    error_message      text,
    CHECK (watermark_end >= watermark_start)
);

CREATE TABLE archive.requests_backup_config (
    config_id   boolean PRIMARY KEY DEFAULT true,
    s3_bucket   text NOT NULL,
    s3_region   text NOT NULL,
    s3_prefix   text NOT NULL DEFAULT 'backup',
    kms_key_id  text,
    enabled     boolean NOT NULL DEFAULT true,
    updated_at  timestamp with time zone NOT NULL DEFAULT clock_timestamp(),
    CONSTRAINT requests_backup_config_singleton CHECK (config_id)
);
