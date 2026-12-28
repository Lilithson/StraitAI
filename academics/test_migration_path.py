from io import StringIO

from django.core.management import call_command
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase

from academics.models import Grade, GradeChange, StudentProfile
from outcomes.services import student_scores


class UpgradeTests(TransactionTestCase):
    """Round trip the new migrations only on Django's isolated test fixture."""

    def test_existing_records_survive_without_backfill(self):
        executor = MigrationExecutor(connection)
        latest = executor.loader.graph.leaf_nodes()
        previous = [("academics", "0007_grade_entry")]

        def results():
            student = StudentProfile.objects.get(student_number="DEMO001")
            return (
                list(Grade.objects.order_by("pk").values_list()),
                [[r.score for r in group] for group in student_scores(student)],
            )

        try:
            executor.migrate(previous)
            call_command("seed_demo", stdout=StringIO())
            baseline = results()
            MigrationExecutor(connection).migrate(latest)
            self.assertEqual(results(), baseline)
            self.assertFalse(GradeChange.objects.exists())
            call_command("refresh_assessment_snapshot", stdout=StringIO())
            MigrationExecutor(connection).migrate(previous)
            self.assertEqual(results(), baseline)
            with connection.cursor() as cursor:
                cursor.execute("SELECT to_regclass('straitai_assessment_snapshot'), "
                               "to_regclass('academics_gradechange'), to_regproc('straitai_grade_change')")
                self.assertEqual(cursor.fetchone(), (None, None, None))
        finally:
            MigrationExecutor(connection).migrate(latest)
