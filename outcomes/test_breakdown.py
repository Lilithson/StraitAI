from datetime import date
from decimal import Decimal
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from academics.models import AcademicTerm, CourseOffering, StudentProfile

from .services import student_scores


class ScoreBreakdownTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", stdout=StringIO())
        cls.student = StudentProfile.objects.select_related("department", "user").get(
            user__username="demo_elif"
        )
        cls.other = StudentProfile.objects.get(user__username="demo_student")
        cls.offering = CourseOffering.objects.get(course__code="CSE311")
        cls.enrollment = cls.offering.enrollments.get(student=cls.student)
        cls.url = reverse("student-outcomes")

    def setUp(self):
        self.client.force_login(self.student.user)

    def test_worked_example_reconciles_both_stages(self):
        page = self.client.get(self.url)
        self.assertContains(page, "Show calculation")
        self.assertContains(page, "Midterm")
        self.assertContains(page, "Project")
        self.assertContains(page, "CSE311")
        self.assertContains(page, "Fall 2026")
        self.assertContains(page, "Assessment weight")
        self.assertContains(page, "Assessment-to-LO weight")
        self.assertContains(page, "LO-to-PO weight")
        self.assertContains(page, "254.857143")
        self.assertContains(page, "85.0")
        first, second = page.context["learning_scores"]
        self.assertEqual((first.numerator, first.denominator), (86, 1))
        self.assertEqual((second.numerator, second.denominator), (116, Decimal("1.4")))
        self.assertEqual([part.product for part in first.contributions], [54, 32])
        po = page.context["program_scores"][0]
        self.assertEqual(po.denominator, 3)
        self.assertEqual(po.numerator, Decimal(172) + Decimal(580) / 7)
        self.assertEqual(po.score, po.numerator / po.denominator)
        self.assertEqual(po.contributions[1].score, Decimal(580) / 7)
        self.assertContains(page, f'href="#lo-{first.outcome.pk}"')

    def test_missing_grade_is_excluded_and_zero_is_included(self):
        self.enrollment.grades.filter(assessment__title="Project").delete()
        self.enrollment.grades.update(score=0)
        page = self.client.get(self.url)
        first = page.context["learning_scores"][0]
        self.assertEqual(first.score, 0)
        self.assertTrue(first.partial)
        self.assertEqual(first.denominator, Decimal("0.6"))
        self.assertEqual([part.product for part in first.contributions], [0, None])
        self.assertContains(page, "Excluded")
        self.assertContains(page, "0.00")
        self.assertContains(page, "Partial")
        self.enrollment.grades.all().delete()
        page = self.client.get(self.url)
        self.assertIsNone(page.context["program_scores"][0].score)
        self.assertEqual(page.context["program_scores"][0].denominator, 0)
        self.assertContains(page, "No data")

    def test_repeated_offering_has_its_own_grade_and_contribution(self):
        term = AcademicTerm.objects.create(
            code="SPRING", name="Spring 2027", start_date=date(2027, 2, 1), end_date=date(2027, 6, 1)
        )
        repeat = self.offering.course.offerings.create(term=term, instructor=self.offering.instructor)
        enrollment = repeat.enrollments.create(student=self.student)
        quiz = repeat.assessments.create(title="Repeat quiz", weight=100)
        lo = repeat.learning_outcomes.create(number=1, description="Repeat outcome")
        quiz.mappings.create(learning_outcome=lo, weight=1)
        lo.program_mappings.create(program_outcome=self.student.department.program_outcomes.first(), weight=4)
        enrollment.grades.create(assessment=quiz, score=70)
        page = self.client.get(self.url)
        self.assertContains(page, "Spring 2027")
        self.assertContains(page, "Fall 2026")
        self.assertContains(page, "Repeat quiz")
        po = page.context["program_scores"][0]
        self.assertEqual(po.denominator, 7)
        self.assertEqual(po.contributions[0].product, 280)
        self.assertAlmostEqual(po.score, (Decimal(452) + Decimal(580) / 7) / 7, places=24)

    def test_another_students_grades_are_never_in_the_breakdown(self):
        page = self.client.get(self.url, {"student": self.other.pk})
        self.assertNotContains(page, "CSE321")
        self.assertNotContains(page, "<span>72.00</span>")
        self.client.force_login(self.other.user)
        page = self.client.get(self.url)
        self.assertContains(page, "CSE321")
        self.assertContains(page, "<span>72.00</span>")
        self.assertNotContains(page, "<span>90.00</span>")
        self.assertNotContains(page, "<span>80.00</span>")
        self.client.force_login(get_user_model().objects.get(username="demo_instructor"))
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)

    def test_breakdown_prefetches_assessments_and_reflects_live_edits(self):
        with self.assertNumQueries(5):
            learning, program = student_scores(self.student, include_breakdown=True)
            self.assertEqual(learning[0].contributions[0].source.title, "Midterm")
            self.assertEqual(program[0].contributions[0].source.offering.course.code, "CSE311")
        self.enrollment.grades.filter(assessment__title="Midterm").update(score=60)
        page = self.client.get(self.url)
        self.assertEqual(page.context["learning_scores"][0].numerator, 68)
        self.assertContains(page, "60.00")
        self.assertNotContains(page, "90.00")
