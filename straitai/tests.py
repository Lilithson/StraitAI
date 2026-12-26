from django.db import connection
from django.test import TestCase


class PostgreSQLFoundationTests(TestCase):
    def test_database_is_postgresql(self):
        self.assertEqual(connection.vendor, "postgresql")
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_database(), version()")
            database_name, version = cursor.fetchone()
        self.assertTrue(database_name)
        self.assertIn("PostgreSQL", version)
