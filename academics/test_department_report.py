from datetime import date
from decimal import Decimal
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .models import AcademicTerm, Department, Grade


class DepartmentReportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", stdout=StringIO())
        cls.department = Department.objects.get(code="CSE")
        cls.term = AcademicTerm.objects.get()
        cls.url = reverse("department-report", args=[cls.department.pk])

    def setUp(self):
        self.client.force_login(self.department.head)

    def test_report_shows_coverage_rankings_and_print_controls(self):
        dashboard = self.client.get(reverse("department-dashboard"))
        self.assertContains(dashboard, self.url)
        page = self.client.get(self.url, {"target": "80"})
        rows = page.context["rows"]
        self.assertEqual(len(rows), 11)
        self.assertEqual(page.context["student_count"], 2)
        self.assertAlmostEqual(rows[0].average, Decimal(1784) / 21, places=24)
        self.assertEqual(rows[0].scored, 1)
        self.assertEqual(rows[2].average, 72)
        self.assertIsNone(rows[3].average)
        self.assertContains(page, "85.0")
        self.assertContains(page, "Strongest")
        self.assertContains(page, "Weakest")
        self.assertContains(page, "Below target", count=1)
        self.assertContains(page, "CSE321")
        self.assertContains(page, "No data", count=8)
        self.assertContains(page, "@media print")
        self.assertContains(page, "Print report")
        self.assertNotContains(page, "demo_elif")

    def test_zero_and_partial_scores_count_once_per_student(self):
        enrollment = self.department.courses.get(code="CSE311").offerings.get().enrollments.get(
            student__user__username="demo_student"
        )
        enrollment.grades.create(assessment=enrollment.offering.assessments.get(title="Midterm"), score=0)
        page = self.client.get(self.url)
        row = page.context["rows"][0]
        self.assertAlmostEqual(row.average, Decimal(892) / 21, places=24)
        self.assertEqual((row.scored, row.partial), (2, 1))
        self.assertEqual(page.context["student_count"], 2)

    def test_mapped_courses_are_combined_before_averaging_students(self):
        second = self.department.courses.get(code="CSE321").offerings.get()
        second.learning_outcomes.get().program_mappings.create(
            program_outcome=self.department.program_outcomes.first(), weight=3
        )
        first = self.department.courses.get(code="CSE311").offerings.get()
        other = first.enrollments.get(student__user__username="demo_student")
        other.grades.create(assessment=first.assessments.get(title="Midterm"), score=0)
        row = self.client.get(self.url).context["rows"][0]
        # Elif contributes her full score. The other student's two courses yield (0 + 72) / 2.
        self.assertAlmostEqual(row.average, (Decimal(1784) / 21 + 36) / 2, places=24)
        self.assertEqual((row.scored, row.partial, row.missing), (2, 1, 0))
        self.assertEqual(row.courses, ["CSE311", "CSE321"])

    def test_department_without_offerings_has_an_empty_report(self):
        other = Department.objects.create(code="BIO", name="Biology", head=self.department.head)
        page = self.client.get(reverse("department-report", args=[other.pk]))
        self.assertContains(page, "No course offerings in this department.")
        self.assertNotContains(page, "Fall 2026")

    def test_term_filter_excludes_other_grades_and_handles_empty_roster(self):
        spring = AcademicTerm.objects.create(
            code="SPRING", name="Spring", start_date=date(2027, 2, 1), end_date=date(2027, 6, 1)
        )
        course = self.department.courses.get(code="CSE311")
        original = course.offerings.get()
        offering = course.offerings.create(term=spring, instructor=original.instructor)
        page = self.client.get(self.url)
        self.assertEqual(page.context["student_count"], 0)
        self.assertContains(page, "No students enrolled")
        enrollment = offering.enrollments.create(student=original.enrollments.first().student)
        assessment = offering.assessments.create(title="Exam", weight=100)
        outcome = offering.learning_outcomes.create(number=1, description="Analysis")
        assessment.mappings.create(learning_outcome=outcome, weight=1)
        outcome.program_mappings.create(program_outcome=self.department.program_outcomes.first(), weight=1)
        enrollment.grades.create(assessment=assessment, score=40)
        self.assertEqual(self.client.get(self.url).context["rows"][0].average, 40)
        fall = self.client.get(self.url, {"term": self.term.pk})
        self.assertAlmostEqual(fall.context["rows"][0].average, Decimal(1784) / 21, places=24)

    def test_rejects_foreign_terms_and_invalid_targets(self):
        other = Department.objects.create(code="BIO", name="Biology")
        term = AcademicTerm.objects.create(
            code="BIO", name="Biology term", start_date=date(2025, 1, 1), end_date=date(2025, 6, 1)
        )
        other.courses.create(code="BIO101", title="Biology").offerings.create(
            term=term, instructor=self.department.courses.first().offerings.get().instructor
        )
        self.assertNotContains(self.client.get(self.url), "Biology term")
        for params in ({"term": term.pk}, {"term": "invalid"}, {"target": "101"}, {"target": "NaN"}):
            with self.subTest(params=params):
                page = self.client.get(self.url, params)
                self.assertEqual(page.status_code, 400)
                self.assertNotContains(page, "85.0", status_code=400)

    def test_only_assigned_head_can_view_report(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)
        users = get_user_model().objects
        other = users.create_user(username="other_head", is_staff=True)
        Department.objects.create(code="BIO", name="Biology", head=other)
        for user in (other, users.get(username="demo_elif"), users.get(username="demo_instructor")):
            self.client.force_login(user)
            self.assertEqual(self.client.get(self.url).status_code, 404)
        self.client.force_login(self.department.head)
        self.assertEqual(self.client.post(self.url).status_code, 405)

    def test_scores_refresh_and_ties_share_rank(self):
        Grade.objects.update(score=70)
        page = self.client.get(self.url)
        self.assertContains(page, "Strongest", count=3)
        self.assertContains(page, "Weakest", count=3)
        self.assertContains(page, "70.0", count=3)
