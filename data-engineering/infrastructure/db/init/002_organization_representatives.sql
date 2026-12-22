-- Local dev seed for the Organization Representatives API (issue #773).
--
-- Column names and types come from database/mock-data-generation/db_info.json.
-- Only the users columns this API reads are created. All rows are synthetic.
-- user_org_map has no primary key here (the real table has one on user_id,
-- org_id) so a duplicate mapping can be seeded to test de-duplication.

CREATE SCHEMA IF NOT EXISTS virginia_dev_saayam_rdbms;

CREATE TABLE IF NOT EXISTS virginia_dev_saayam_rdbms.users (
    user_id VARCHAR(255) PRIMARY KEY,
    full_name VARCHAR(255),
    primary_email_address VARCHAR(255),
    primary_phone_number VARCHAR(255),
    addr_ln1 VARCHAR(255),
    addr_ln2 VARCHAR(255),
    addr_ln3 VARCHAR(255),
    city_name VARCHAR(255),
    zip_code VARCHAR(255)
);

CREATE TABLE IF NOT EXISTS virginia_dev_saayam_rdbms.user_org_map (
    user_id VARCHAR(255) NOT NULL,
    org_id VARCHAR(255) NOT NULL,
    user_role VARCHAR(50),
    created_at TIMESTAMP DEFAULT now(),
    last_updated_at TIMESTAMP DEFAULT now()
);

INSERT INTO virginia_dev_saayam_rdbms.users
    (user_id, full_name, primary_email_address, primary_phone_number, addr_ln1, addr_ln2, addr_ln3, city_name, zip_code)
VALUES
    ('SID-00-000-000-000-000-001', 'John Smith', 'john@example.com', '+1-925-555-0101', '123 Main Street', NULL, NULL, 'San Ramon', '94583'),
    ('SID-00-000-000-000-000-002', 'Sarah Johnson', 'sarah@example.com', '+1-925-555-0102', '456 Park Avenue', NULL, NULL, 'Dublin', '94568'),
    ('SID-00-000-000-000-000-003', 'Alex Rivera', 'alex@example.com', '+1-925-555-0103', '789 Oak Road', '', '  ', NULL, '94550'),
    ('SID-00-000-000-000-000-004', 'Maya Chen', 'maya@example.com', NULL, NULL, NULL, NULL, NULL, NULL),
    ('SID-00-000-000-000-000-005', 'Omar Haddad', NULL, '+1-925-555-0105', '12 Lake Drive', 'Suite 4', 'Building B', 'Pleasanton', '94566');

INSERT INTO virginia_dev_saayam_rdbms.user_org_map (user_id, org_id, user_role)
VALUES
    ('SID-00-000-000-000-000-002', 'ORG-001', 'MEMBER'),
    ('SID-00-000-000-000-000-001', 'ORG-001', 'ADMIN'),
    ('SID-00-000-000-000-000-003', 'ORG-002', 'ADMIN'),
    ('SID-00-000-000-000-000-004', 'ORG-002', 'MEMBER'),
    ('SID-00-000-000-000-000-005', 'ORG-002', 'MEMBER'),
    ('SID-00-000-000-000-000-001', 'ORG-003', 'ADMIN'),
    ('SID-00-000-000-000-000-001', 'ORG-003', 'MEMBER');
