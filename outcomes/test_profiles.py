from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from academics.catalog import OFFICIAL_OUTCOMES
from academics.models import AcademicTerm, Department, InstructorProfile, StudentProfile
from .services import student_scores


class StudentOutcomeTests(TestCase):
    def setUp(self):
        users = get_user_model().objects
        self.department = Department.objects.create(code="CSE", name="Computing")
        self.catalog = [
            self.department.program_outcomes.create(number=number, wording=wording)
            for number, wording in enumerate(OFFICIAL_OUTCOMES, start=1)
        ]
        teacher = users.create_user(username="teacher")
        teacher.groups.add(Group.objects.create(name="Instructor"))
        self.teacher = InstructorProfile.objects.create(user=teacher)
        self.term = AcademicTerm.objects.create(
            code="FALL", name="Fall", start_date=date(2026, 9, 1), end_date=date(2027, 1, 31)
        )
        self.group = Group.objects.create(name="Student")
        self.student = self.make_student("Elif")
        self.enrollment = self.enroll("CSE311")
        self.offering = self.enrollment.offering
        self.midterm = self.offering.assessments.create(title="Midterm", weight=40)
        self.project = self.offering.assessments.create(title="Project", weight=60)
        self.lo1 = self.offering.learning_outcomes.create(number=1, description="First outcome")
        self.lo2 = self.offering.learning_outcomes.create(number=2, description="Second outcome")
        self.midterm.mappings.create(learning_outcome=self.lo1, weight="0.6")
        self.project.mappings.create(learning_outcome=self.lo1, weight="0.4")
        self.midterm.mappings.create(learning_outcome=self.lo2, weight="0.4")
        self.project.mappings.create(learning_outcome=self.lo2, weight=1)
        self.lo1.program_mappings.create(program_outcome=self.catalog[0], weight=2)
        self.lo2.program_mappings.create(program_outcome=self.catalog[0], weight=1)
        self.lo2.program_mappings.create(program_outcome=self.catalog[1], weight=1)
        self.client.force_login(self.student.user)
        self.url = reverse("student-outcomes")

    def make_student(self, name):
        user = get_user_model().objects.create_user(username=name)
        user.groups.add(self.group)
        return StudentProfile.objects.create(user=user, department=self.department, student_number=name)

    def enroll(self, code):
        course = self.department.courses.create(code=code, title="Software")
        offering = course.offerings.create(term=self.term, instructor=self.teacher)
        return offering.enrollments.create(student=self.student)

    def test_elif_example_retains_precision_until_display(self):
        self.enrollment.grades.create(assessment=self.midterm, score=90)
        self.enrollment.grades.create(assessment=self.project, score=80)
        page = self.client.get(self.url)
        learning = page.context["learning_scores"]
        program = page.context["program_scores"]
        self.assertEqual(learning[0].score, Decimal(86))
        self.assertEqual(learning[1].score, Decimal(580) / 7)
        self.assertAlmostEqual(program[0].score, Decimal(1784) / 21, places=24)
        self.assertEqual(program[1].score, Decimal(580) / 7)
        self.assertEqual(len(program), 11)
        self.assertContains(page, "85.0")
        self.assertContains(page, "82.9")
        self.assertContains(page, "86.0")
        self.assertContains(self.client.get(reverse("student-dashboard")), self.url)

    def test_missing_grades_zero_and_live_edits(self):
        page = self.client.get(self.url)
        self.assertIsNone(page.context["program_scores"][0].score)
        self.assertContains(page, "No data")
        grade = self.enrollment.grades.create(assessment=self.midterm, score=0)
        page = self.client.get(self.url)
        self.assertEqual(page.context["program_scores"][0].score, 0)
        self.assertContains(page, "Partial")
        grade.score = 75
        grade.save()
        self.assertEqual(self.client.get(self.url).context["program_scores"][0].score, 75)
        self.enrollment.grades.create(assessment=self.project, score=70)
        self.assertNotContains(self.client.get(self.url), "Partial")

    def test_cross_course_weights_use_only_available_edges(self):
        self.enrollment.grades.create(assessment=self.midterm, score=90)
        self.enrollment.grades.create(assessment=self.project, score=80)
        other = self.enroll("CSE321")
        outcome = other.offering.learning_outcomes.create(number=1, description="Other course")
        outcome.program_mappings.create(program_outcome=self.catalog[0], weight=3)
        assessment = other.offering.assessments.create(title="Quiz", weight=100)
        assessment.mappings.create(learning_outcome=outcome, weight=1)
        first = self.client.get(self.url).context["program_scores"][0]
        self.assertAlmostEqual(first.score, Decimal(1784) / 21, places=24)
        self.assertEqual((first.available, first.total), (2, 3))
        other.grades.create(assessment=assessment, score=80)
        updated = self.client.get(self.url).context["program_scores"][0]
        self.assertAlmostEqual(updated.score, (Decimal(172) + Decimal(580) / 7 + 240) / 6, places=24)
        self.assertEqual((updated.available, updated.total), (3, 3))

    def test_only_authenticated_students_see_their_own_records(self):
        other = self.make_student("Other")
        other.enrollments.create(offering=self.offering).grades.create(assessment=self.midterm, score=99)
        page = self.client.get(self.url, {"student": other.pk})
        self.assertIsNone(page.context["program_scores"][0].score)
        self.client.force_login(other.user)
        self.assertEqual(self.client.get(self.url).context["program_scores"][0].score, 99)
        self.client.force_login(self.teacher.user)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)

    def test_mapping_edits_update_both_stages_without_cached_results(self):
        self.enrollment.grades.create(assessment=self.midterm, score=90)
        self.enrollment.grades.create(assessment=self.project, score=80)
        link = self.lo1.assessment_mappings.get(assessment=self.midterm)
        link.weight = Decimal("0.4")
        link.save()
        learning, program = student_scores(self.student)
        self.assertEqual(learning[0].score, 85)
        self.assertAlmostEqual(program[0].score, (Decimal(170) + Decimal(580) / 7) / 3, places=24)
        edge = self.lo1.program_mappings.get()
        edge.weight = 1
        edge.save()
        self.assertAlmostEqual(
            student_scores(self.student)[1][0].score, (Decimal(85) + Decimal(580) / 7) / 2, places=24
        )

    def test_repeated_course_offerings_keep_their_own_grades_and_weights(self):
        self.enrollment.grades.create(assessment=self.midterm, score=90)
        spring = AcademicTerm.objects.create(
            code="SPRING", name="Spring", start_date=date(2027, 2, 1), end_date=date(2027, 6, 30)
        )
        repeat = self.offering.course.offerings.create(term=spring, instructor=self.teacher)
        enrollment = repeat.enrollments.create(student=self.student)
        quiz = repeat.assessments.create(title="Midterm", weight=100)
        outcome = repeat.learning_outcomes.create(number=1, description="Repeated course")
        quiz.mappings.create(learning_outcome=outcome, weight=1)
        outcome.program_mappings.create(program_outcome=self.catalog[0], weight=3)
        enrollment.grades.create(assessment=quiz, score=70)
        with self.assertNumQueries(5):
            learning, program = student_scores(self.student)
        self.assertEqual([item.score for item in learning], [70, 90, 90])
        self.assertEqual(program[0].score, 80)
        self.assertTrue(program[0].partial)

    def test_no_enrollments_and_unmapped_outcomes_show_no_data(self):
        self.enrollment.delete()
        page = self.client.get(self.url)
        self.assertEqual(page.context["learning_scores"], [])
        self.assertEqual(len(page.context["program_scores"]), 11)
        self.assertTrue(all(item.score is None for item in page.context["program_scores"]))
        self.assertContains(page, "No learning outcomes are available")
        enrollment = self.enroll("CSE321")
        enrollment.offering.learning_outcomes.create(number=1, description="Unmapped")
        page = self.client.get(self.url)
        self.assertIsNone(page.context["learning_scores"][0].score)
        self.assertContains(page, "Unmapped")
