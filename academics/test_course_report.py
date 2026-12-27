from datetime import date
from decimal import Decimal
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .models import AcademicTerm, CourseOffering, InstructorProfile


class CourseReportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", stdout=StringIO())
        cls.offering = CourseOffering.objects.get(course__code="CSE311")
        cls.other = CourseOffering.objects.get(course__code="CSE321")
        cls.instructor = cls.offering.instructor.user
        cls.url = reverse("course-report", args=[cls.offering.pk])

    def setUp(self):
        self.client.force_login(self.instructor)

    def test_assessment_and_outcome_averages_show_coverage(self):
        dashboard = self.client.get(reverse("instructor-dashboard"))
        self.assertContains(dashboard, self.url)
        page = self.client.get(self.url)
        self.assertEqual(page.context["student_count"], 2)
        midterm, project = page.context["assessments"]
        self.assertEqual((midterm.average, project.average), (90, 80))
        self.assertEqual((midterm.scored, midterm.missing), (1, 1))
        first, second = page.context["learning_outcomes"]
        self.assertEqual(first.average, 86)
        self.assertEqual(second.average, Decimal(580) / 7)
        self.assertEqual((second.scored, second.partial, second.missing), (1, 0, 1))
        self.assertAlmostEqual(page.context["program_outcomes"][0].average, Decimal(1784) / 21, places=24)
        self.assertContains(page, "85.0")
        self.assertContains(page, "82.9")
        self.assertContains(page, "Print report")
        self.assertContains(page, "@media print")
        self.assertNotContains(page, "demo_elif")
        self.assertNotContains(page, "Quiz")

    def test_zero_and_partial_grades_contribute_to_the_means(self):
        enrollment = self.offering.enrollments.get(student__user__username="demo_student")
        enrollment.grades.create(assessment=self.offering.assessments.get(title="Midterm"), score=0)
        page = self.client.get(self.url)
        self.assertEqual(page.context["assessments"][0].average, 45)
        row = page.context["learning_outcomes"][0]
        self.assertEqual(row.average, 43)
        self.assertEqual((row.scored, row.partial, row.missing), (2, 1, 0))
        self.assertAlmostEqual(page.context["program_outcomes"][0].average, Decimal(892) / 21, places=24)

    def test_filters_select_an_assigned_course_and_term(self):
        page = self.client.get(self.url, {"offering": self.other.pk, "section": "assessments"})
        self.assertContains(page, "Quiz")
        self.assertContains(page, "72.0")
        self.assertNotContains(page, "Midterm")
        self.assertNotContains(page, "Explain relational constraints")
        self.assertContains(page, "Fall 2026")
        outcomes = self.client.get(self.url, {"section": "outcomes"})
        self.assertContains(outcomes, "Analyze software requirements")
        self.assertNotContains(outcomes, "Midterm")
        self.assertEqual(self.client.get(self.url, {"section": "unknown"}).status_code, 400)

    def test_reassignment_removes_access_and_filter_option(self):
        other_user = get_user_model().objects.create_user(username="second_teacher")
        other_user.groups.add(self.instructor.groups.get(name="Instructor"))
        self.other.instructor = InstructorProfile.objects.create(user=other_user)
        self.other.save()
        self.assertEqual(self.client.get(reverse("course-report", args=[self.other.pk])).status_code, 404)
        self.assertNotContains(self.client.get(self.url), "CSE321")
        page = self.client.get(self.url, {"offering": self.other.pk})
        self.assertNotContains(page, "Quiz", status_code=400)
        self.client.force_login(other_user)
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_requires_instructor_role_and_read_only_access(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)
        for username in ("demo_head", "demo_elif"):
            self.client.force_login(get_user_model().objects.get(username=username))
            self.assertEqual(self.client.get(self.url).status_code, 403)
        self.client.force_login(self.instructor)
        self.assertEqual(self.client.post(self.url).status_code, 405)
        self.instructor.groups.clear()
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_same_course_in_another_term_has_independent_results(self):
        spring = AcademicTerm.objects.create(
            code="SPRING", name="Spring 2027", start_date=date(2027, 2, 1), end_date=date(2027, 6, 1)
        )
        offering = self.offering.course.offerings.create(term=spring, instructor=self.offering.instructor)
        offering.assessments.create(title="Exam", weight=100)
        page = self.client.get(reverse("course-report", args=[offering.pk]))
        self.assertContains(page, "No students enrolled")
        self.assertContains(page, "Spring 2027")
        self.assertIsNone(page.context["assessments"][0].average)
        self.assertNotContains(page, "85.0")
        offering.enrollments.create(student=self.offering.enrollments.first().student)
        page = self.client.get(reverse("course-report", args=[offering.pk]))
        self.assertEqual(page.context["assessments"][0].missing, 1)
        self.assertContains(page, "No data")
        self.assertContains(page, "No learning outcomes configured")
