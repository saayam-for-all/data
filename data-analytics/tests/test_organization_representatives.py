"""Run from data-analytics with python -m unittest discover -s tests -v.

For PostgreSQL tests set ORG_REPRESENTATIVES_TEST_DSN to a disposable local
database without the analytics schema. Each test rolls back its fixtures.
"""

import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch

import psycopg2

from lambda_functions import data_Organization_representative as api

SAMPLES = Path(__file__).with_name("organization_representatives.json")
PAYLOADS = json.loads(SAMPLES.read_text())
TEST_DSN = os.getenv("ORG_REPRESENTATIVES_TEST_DSN")


class HandlerTests(unittest.TestCase):
    def setUp(self):
        connection_patch = patch.object(api, "get_db_connection")
        self.connect = connection_patch.start()
        self.addCleanup(connection_patch.stop)
        self.cursor = self.connect.return_value.cursor.return_value.__enter__.return_value

    def test_invalid_requests_do_not_open_connection(self):
        invalid_values = [None, 1, False, [], {}, "x" * 256, "a\0b"]
        events = [PAYLOADS["blank"], PAYLOADS["missing"], None, []]
        events.extend({"org_id": value} for value in invalid_values)
        for event in events:
            with self.subTest(event=event):
                response = api.lambda_handler(event, None)
                self.assertEqual(response["statusCode"], 400)
                self.assertIn("error", response["body"])
        self.connect.assert_not_called()

    def test_returns_contacts_and_count(self):
        contacts = [{"user_id": "U1"}, {"user_id": "U2"}]
        self.cursor.fetchall.return_value = contacts
        response = api.lambda_handler(PAYLOADS["multiple"], None)
        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(response["body"], {
            "org_id": "ORG-001", "total_representatives": 2, "representatives": contacts
        })

    def test_parameter_binding_and_empty_result(self):
        self.cursor.fetchall.return_value = []
        org_id = "ORG-001' OR TRUE --"
        response = api.lambda_handler({"org_id": f" {org_id} "}, None)
        self.cursor.execute.assert_called_once_with(api.REPRESENTATIVES_SQL, (org_id,))
        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(response["body"], {
            "org_id": org_id, "total_representatives": 0, "representatives": []
        })
        self.connect.return_value.close.assert_called_once()

    def test_connection_error_is_sanitized(self):
        self.connect.side_effect = psycopg2.OperationalError("private connection details")
        with self.assertLogs(api.logger, "ERROR") as logs:
            response = api.lambda_handler(PAYLOADS["multiple"], None)
        self.assertEqual(response["statusCode"], 500)
        self.assertNotIn("private connection details", str(response) + str(logs.output))

    def test_query_failure_closes_connection(self):
        self.cursor.execute.side_effect = psycopg2.DatabaseError()
        with self.assertLogs(api.logger, "ERROR"):
            self.assertEqual(api.lambda_handler(PAYLOADS["multiple"], None)["statusCode"], 500)
        self.connect.return_value.close.assert_called_once()


@unittest.skipUnless(TEST_DSN, "Set ORG_REPRESENTATIVES_TEST_DSN for local PostgreSQL")
class PostgreSQLTests(unittest.TestCase):
    def setUp(self):
        with patch.dict(os.environ, {"ORG_REPRESENTATIVES_LOCAL_DSN": TEST_DSN}):
            connection = api.get_db_connection()
        self.addCleanup(connection.close)
        with connection.cursor() as cursor:
            # Allow a duplicate mapping to exercise the API's deduplication.
            cursor.execute("""
                CREATE SCHEMA virginia_dev_saayam_rdbms;
                SET LOCAL search_path TO virginia_dev_saayam_rdbms;
                CREATE TABLE users (
                    user_id varchar(255) PRIMARY KEY, full_name text,
                    addr_ln1 text, addr_ln2 text, addr_ln3 text, city_name text,
                    zip_code text, primary_email_address text, primary_phone_number text
                );
                CREATE TABLE user_org_map (org_id varchar(255), user_id text, user_role text);
                INSERT INTO users VALUES
                    ('U2', 'Sarah Johnson', NULL, NULL, NULL, NULL, NULL, NULL, NULL),
                    ('U1', 'John Smith', ' 123 Main Street ', NULL, ' ', 'San Ramon',
                     '94583', 'john@example.com', '+1-925-555-0101'),
                    ('U3', 'Pat Lee', NULL, 'Suite 2', NULL, 'Dublin', NULL, NULL, NULL);
                INSERT INTO user_org_map VALUES
                    ('ORG-001', 'U2', 'member'), ('ORG-001', 'U1', 'admin'),
                    ('ORG-001', 'U1', 'member'), ('ORG-002', 'U3', 'member');
            """)
        self.connection = connection

    def request(self, payload):
        with patch.object(api, "get_db_connection", return_value=self.connection):
            response = api.lambda_handler(payload, None)
        self.assertEqual(response["statusCode"], 200)
        return response["body"]

    def test_unique_sorted_contacts(self):
        body = self.request(PAYLOADS["multiple"])
        self.assertEqual(body, {
            "org_id": "ORG-001", "total_representatives": 2,
            "representatives": [
                {"user_id": "U1", "full_name": "John Smith",
                 "address": "123 Main Street, San Ramon, 94583",
                 "email": "john@example.com", "contact_number": "+1-925-555-0101"},
                {"user_id": "U2", "full_name": "Sarah Johnson",
                 "address": "", "email": None, "contact_number": None},
            ],
        })

    def test_other_organization(self):
        body = self.request(PAYLOADS["single"])
        self.assertEqual(body["total_representatives"], 1)
        self.assertEqual(body["representatives"][0]["user_id"], "U3")
        self.assertEqual(body["representatives"][0]["address"], "Suite 2, Dublin")

    def test_unknown_organization(self):
        self.assertEqual(self.request(PAYLOADS["unknown"])["representatives"], [])

    def test_sql_injection_is_literal(self):
        self.assertEqual(self.request({"org_id": "' OR TRUE --"})["representatives"], [])
