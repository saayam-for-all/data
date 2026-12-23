-- Synthetic data for the Organization Representatives API (Issue #773).
-- Load only into a throwaway local database; never into a shared environment.
-- Column names and types follow database/mock-data-generation/db_info.json.

CREATE SCHEMA virginia_dev_saayam_rdbms;
SET search_path TO virginia_dev_saayam_rdbms;

CREATE TABLE users (
    user_id varchar(255) PRIMARY KEY,
    full_name varchar(255),
    primary_email_address varchar(255),
    primary_phone_number varchar(255),
    addr_ln1 varchar(255),
    addr_ln2 varchar(255),
    addr_ln3 varchar(255),
    city_name varchar(255),
    zip_code varchar(255),
    gender varchar(255),
    dob date
);

-- The real table has a (user_id, org_id) primary key. It is omitted here so
-- duplicate mappings can be inserted to exercise deduplication.
CREATE TABLE user_org_map (
    user_id varchar(255),
    org_id varchar(255),
    user_role varchar(50)
);

INSERT INTO users VALUES
 ('SID-00-000-000-000-000-001', 'John Smith',    'john@example.com',   '+1-925-555-0101', '123 Main Street', NULL, NULL, 'San Ramon', '94583', 'M', '1980-01-01'),
 ('SID-00-000-000-000-000-002', 'Sarah Johnson', 'sarah@example.com',  '+1-925-555-0102', '456 Park Avenue', NULL, NULL, 'Dublin', '94568', 'F', '1985-02-02'),
 ('SID-00-000-000-000-000-003', 'Alex Kim',      'alex@example.com',   '+1-925-555-0103', '  9 Oak Rd ', '   ', '', 'Pleasanton', NULL, NULL, NULL),
 ('SID-00-000-000-000-000-004', 'Alex Kim',      NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL),
 ('SID-00-000-000-000-000-005', 'Priya Patel',   'priya@example.com',  '+1-925-555-0105', '1 Elm St', 'Suite 200', 'Building B', 'Fremont', '94536', 'F', '1990-05-05'),
 ('SID-00-000-000-000-000-006', NULL,            'noname@example.com', NULL, NULL, NULL, NULL, 'Austin', NULL, NULL, NULL),
 ('SID-00-000-000-000-000-007', 'Unmapped User', 'unmapped@example.com', NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL);

INSERT INTO user_org_map VALUES
 ('SID-00-000-000-000-000-002', 'ORG-001', 'admin'),
 ('SID-00-000-000-000-000-001', 'ORG-001', 'member'),
 ('SID-00-000-000-000-000-004', 'ORG-002', 'member'),
 ('SID-00-000-000-000-000-003', 'ORG-002', 'admin'),
 ('SID-00-000-000-000-000-005', 'ORG-002', 'member'),
 ('SID-00-000-000-000-000-006', 'ORG-002', 'member'),
 ('SID-00-000-000-000-000-005', 'ORG-DUP', 'admin'),
 ('SID-00-000-000-000-000-005', 'ORG-DUP', 'member'),
 ('SID-00-000-000-000-000-005', 'ORG-DUP', 'member'),
 ('SID-99-MISSING-USER',        'ORG-ORPHAN', 'member');
