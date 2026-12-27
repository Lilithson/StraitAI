from io import StringIO

from django.core.management import call_command
from django.db import transaction
from django.test import TestCase
from django.urls import reverse

from .management.commands.benchmark_reports import make_cohort
from .models import Department, Enrollment, Grade


class ReportQueryTests(TestCase):
    def test_report_query_counts_stay_bounded_as_the_roster_grows(self):
        for size in (2, 40):
            with self.subTest(students=size):
                self.check_cohort(size)

    def check_cohort(self, size):
        with transaction.atomic():
            department, offering = make_cohort(size)
            for name, user, pk in (
                ("course-report", offering.instructor.user, offering.pk),
                ("department-report", department.head, department.pk),
            ):
                self.client.force_login(user)
                with self.assertNumQueries(13):
                    page = self.client.get(reverse(name, args=[pk]))
                self.assertEqual(page.status_code, 200)
                self.assertEqual(page.context["student_count"], size)
            transaction.set_rollback(True)

    def test_benchmark_rolls_back_synthetic_data(self):
        output = StringIO()
        call_command("benchmark_reports", students=2, stdout=output)
        self.assertIn("Course:", output.getvalue())
        self.assertIn("Department:", output.getvalue())
        self.assertFalse(Department.objects.exists())
        self.assertFalse(Enrollment.objects.exists())
        self.assertFalse(Grade.objects.exists())
