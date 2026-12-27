from datetime import date
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .catalog import OFFICIAL_OUTCOMES
from .models import AcademicTerm, Department, StudentProfile


class StudentReportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", stdout=StringIO())
        cls.student = StudentProfile.objects.get(user__username="demo_elif")
        cls.other = StudentProfile.objects.get(user__username="demo_student")
        cls.url = reverse("student-report", args=[cls.student.user_id])
        cls.other_url = reverse("student-report", args=[cls.other.user_id])

    def setUp(self):
        self.client.force_login(self.student.user)

    def test_report_is_linked_and_includes_the_full_profile(self):
        for page in ("student-dashboard", "student-outcomes"):
            self.assertContains(self.client.get(reverse(page)), self.url)
        report = self.client.get(self.url)
        self.assertContains(report, "Print report")
        self.assertContains(report, "@media print")
        self.assertContains(report, "DEMO001")
        self.assertContains(report, "CSE311")
        self.assertContains(report, "Fall 2026")
        self.assertContains(report, "Midterm")
        self.assertContains(report, "90.00")
        self.assertContains(report, "80.00")
        self.assertContains(report, "86.0")
        self.assertContains(report, "85.0")
        self.assertContains(report, "82.9")
        self.assertContains(report, "254.857143")
        self.assertContains(report, "LO-to-PO weight")
        self.assertContains(report, "Assessment-to-LO weight")
        self.assertNotContains(report, "<details")
        self.assertEqual(len(report.context["program_scores"]), 11)
        for wording in OFFICIAL_OUTCOMES:
            self.assertContains(report, wording)
        self.assertIn("private", report["Cache-Control"])
        self.assertIn("no-store", report["Cache-Control"])

    def test_access_is_limited_to_the_authenticated_student(self):
        report = self.client.get(self.url, {"student": self.other.pk})
        self.assertNotContains(report, "DEMO002")
        self.assertNotContains(report, "CSE321")
        self.assertNotContains(report, "<td>72.00</td>")
        self.assertNotContains(self.client.get(self.other_url), "DEMO002", status_code=404)
        self.client.force_login(self.other.user)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        page = self.client.get(self.other_url)
        self.assertContains(page, "CSE321")
        self.assertContains(page, "72.00")
        self.assertContains(page, "Not entered")
        self.assertContains(page, "Excluded")
        self.assertContains(page, "No score is available because the included weight is zero.")
        self.assertNotContains(page, "90.00")
        self.assertNotContains(page, "80.00")
        self.assertEqual(self.client.post(self.other_url).status_code, 405)
        for username in ("demo_instructor", "demo_head"):
            self.client.force_login(get_user_model().objects.get(username=username))
            self.assertEqual(self.client.get(self.url).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)

    def test_report_shows_unmapped_grades_and_all_terms(self):
        enrollment = self.student.enrollments.get()
        original = enrollment.offering
        spring = AcademicTerm.objects.create(
            code="SPRING", name="Spring 2027", start_date=date(2027, 2, 1), end_date=date(2027, 6, 1)
        )
        repeat = original.course.offerings.create(term=spring, instructor=original.instructor)
        second = repeat.enrollments.create(student=self.student)
        quiz = repeat.assessments.create(title="Unmapped quiz", weight=10)
        second.grades.create(assessment=quiz, score=0)
        repeat.assessments.create(title="Pending exam", weight=90)
        page = self.client.get(self.url, {"term": spring.pk})
        self.assertContains(page, "Spring 2027")
        self.assertContains(page, "Fall 2026")
        self.assertContains(page, "Unmapped quiz")
        self.assertContains(page, "0.00")
        self.assertContains(page, "Pending exam")
        self.assertContains(page, "Not entered")
        self.assertContains(page, "85.0")
        self.assertEqual(len(page.context["enrollments"]), 2)

    def test_empty_profile_and_live_grade_changes(self):
        enrollment = self.student.enrollments.get()
        enrollment.grades.filter(assessment__title="Midterm").update(score=0)
        report = self.client.get(self.url)
        self.assertContains(report, "0.00")
        self.assertNotContains(report, "90.00")
        enrollment.grades.all().delete()
        enrollment.delete()
        report = self.client.get(self.url)
        self.assertContains(report, "No enrolled courses")
        self.assertContains(report, "No data", count=11)
        self.assertNotContains(report, "Midterm")
        self.assertNotContains(report, "CSE311")

    def test_missing_profile_is_rejected_and_empty_catalog_is_explained(self):
        user = get_user_model().objects.create_user(username="unconfigured")
        user.groups.add(self.student.user.groups.get(name="Student"))
        profile = StudentProfile.objects.create(
            user=user,
            student_number="EMPTY",
            department=Department.objects.create(code="BIO", name="Biology"),
        )
        self.client.force_login(user)
        url = reverse("student-report", args=[profile.user_id])
        self.assertContains(self.client.get(url), "No program outcomes are configured")
        profile.delete()
        self.assertEqual(self.client.get(url).status_code, 404)
