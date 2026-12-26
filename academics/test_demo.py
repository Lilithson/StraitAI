from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from io import StringIO
from threading import Barrier

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection, connections
from django.db.models.deletion import ProtectedError
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse

from outcomes.services import student_scores

from .catalog import OFFICIAL_OUTCOMES
from .models import (
    AssessmentLOMapping, CourseOffering, Department, Enrollment, Grade,
    LOPOMapping, ProgramOutcome, StudentProfile,
)


def seed():
    call_command("seed_demo", stdout=StringIO())


class DemoFixtureTests(TestCase):
    def test_repeatable_fixture_reproduces_elif_and_separates_students(self):
        seed()
        seed()
        users = get_user_model().objects.filter(username__startswith="demo_")
        self.assertEqual(users.count(), 4)
        self.assertTrue(all(not user.has_usable_password() for user in users))
        department = Department.objects.get(code="CSE")
        self.assertEqual(list(department.program_outcomes.values_list("wording", flat=True)),
                         list(OFFICIAL_OUTCOMES))
        self.assertEqual(CourseOffering.objects.count(), 2)
        self.assertEqual(StudentProfile.objects.count(), 2)
        self.assertEqual(Enrollment.objects.count(), 3)
        self.assertEqual(Grade.objects.count(), 3)
        self.assertEqual(AssessmentLOMapping.objects.count(), 5)
        self.assertEqual(LOPOMapping.objects.count(), 4)
        elif_profile = StudentProfile.objects.get(user__username="demo_elif")
        learning, program = student_scores(elif_profile)
        self.assertEqual([item.score for item in learning], [Decimal(86), Decimal(580) / 7])
        self.assertAlmostEqual(program[0].score, Decimal(1784) / 21, places=24)
        self.assertEqual(program[1].score, Decimal(580) / 7)
        self.assertEqual(len(program), 11)
        self.assertIsNone(program[2].score)
        self.client.force_login(elif_profile.user)
        page = self.client.get(reverse("student-dashboard"))
        self.assertContains(page, "85.0")
        self.assertContains(page, "82.9")
        self.assertNotContains(page, "CSE321")
        self.assertNotContains(page, "72.00")
        self.client.force_login(CourseOffering.objects.get(course__code="CSE311").instructor.user)
        instructor_page = self.client.get(reverse("instructor-dashboard"))
        self.assertContains(instructor_page, "CSE311")
        self.assertContains(instructor_page, "CSE321")
        self.client.force_login(department.head)
        self.assertContains(self.client.get(reverse("department-mappings", args=[department.pk])), "CSE321")

    def test_existing_account_is_never_repurposed(self):
        user = get_user_model().objects.create_user(username="demo_elif")
        with self.assertRaises(CommandError):
            seed()
        self.assertFalse(user.groups.exists())
        self.assertFalse(Department.objects.exists())
        self.assertEqual(get_user_model().objects.count(), 1)

    def test_changed_grade_causes_rollback_without_overwrite(self):
        seed()
        grade = Grade.objects.get(enrollment__student__user__username="demo_elif", assessment__title="Midterm")
        grade.score = 75
        grade.save()
        with self.assertRaises(CommandError):
            seed()
        grade.refresh_from_db()
        self.assertEqual(grade.score, 75)
        self.assertEqual(Grade.objects.count(), 3)

    def test_catalog_conflict_rolls_back_account_and_term_creation(self):
        department = Department.objects.create(code="CSE", name="Computer Engineering")
        department.program_outcomes.create(number=1, wording="Existing department wording")
        with self.assertRaises(CommandError):
            seed()
        self.assertFalse(get_user_model().objects.exists())
        self.assertFalse(CourseOffering.objects.exists())
        self.assertEqual(department.program_outcomes.get().wording, "Existing department wording")

    def test_student_number_collision_rolls_back_the_import(self):
        department = Department.objects.create(code="BIO", name="Biology")
        user = get_user_model().objects.create_user(username="existing")
        StudentProfile.objects.create(user=user, department=department, student_number="DEMO001")
        with self.assertRaises(CommandError):
            seed()
        self.assertEqual(get_user_model().objects.count(), 1)
        self.assertEqual(StudentProfile.objects.count(), 1)
        self.assertFalse(Department.objects.filter(code="CSE").exists())

    def test_local_password_survives_a_repeat_import(self):
        seed()
        user = get_user_model().objects.get(username="demo_elif")
        user.set_password("local-test-only")
        user.save(update_fields=["password"])
        seed()
        user.refresh_from_db()
        self.assertTrue(user.check_password("local-test-only"))


class AcademicIntegrityTests(TestCase):
    def setUp(self):
        seed()
        self.first = CourseOffering.objects.get(course__code="CSE311")
        self.second = CourseOffering.objects.get(course__code="CSE321")
        self.client.force_login(self.first.instructor.user)
        self.midterm = self.first.assessments.get(title="Midterm")
        self.quiz = self.second.assessments.get()
        self.foreign_lo = self.second.learning_outcomes.get()
        self.foreign_enrollment = self.second.enrollments.get()

    def test_cross_offering_requests_leave_the_fixture_unchanged(self):
        before = list(Grade.objects.order_by("pk").values_list("pk", "score"))
        mapping = self.midterm.mappings.get(learning_outcome__number=1)
        for url in (
            reverse("assessment-mappings", args=[self.first.pk, self.midterm.pk]),
            reverse("assessment-mapping-edit", args=[self.first.pk, self.midterm.pk, mapping.pk]),
        ):
            response = self.client.post(url, {"learning_outcome": self.foreign_lo.pk, "weight": 1})
            self.assertIn("learning_outcome", response.context["form"].errors)
        for url in (
            reverse("grade-entry", args=[self.first.pk, self.midterm.pk, self.foreign_enrollment.pk]),
            reverse("grade-entry", args=[self.second.pk, self.midterm.pk, self.foreign_enrollment.pk]),
            reverse("assessment-mappings", args=[self.first.pk, self.quiz.pk]),
        ):
            self.assertEqual(self.client.post(url, {"score": 95}).status_code, 404)
        mapping.refresh_from_db()
        self.assertEqual(mapping.weight, Decimal("0.6"))
        self.assertEqual(AssessmentLOMapping.objects.count(), 5)
        self.assertEqual(list(Grade.objects.order_by("pk").values_list("pk", "score")), before)

    def test_duplicate_and_invalid_writes_preserve_the_original_records(self):
        enrollment = self.first.enrollments.get(student__user__username="demo_elif")
        grade_url = reverse("grade-entry", args=[self.first.pk, self.midterm.pk, enrollment.pk])
        for data in ({"score": 90}, {"score": 101, "original_score": 90}):
            response = self.client.post(grade_url, data)
            self.assertTrue(response.context["form"].errors)
        self.assertEqual(enrollment.grades.get(assessment=self.midterm).score, 90)
        self.assertEqual(enrollment.grades.count(), 2)
        outcome = self.first.learning_outcomes.get(number=1)
        po = ProgramOutcome.objects.get(number=1)
        response = self.client.post(
            reverse("program-mappings", args=[self.first.pk]),
            {"learning_outcome": outcome.pk, "program_outcome": po.pk, "weight": 5},
        )
        self.assertTrue(response.context["form"].errors)
        self.assertEqual(outcome.program_mappings.get().weight, 2)

    def test_graded_enrollment_and_assessment_are_protected(self):
        enrollment = self.first.enrollments.get(student__user__username="demo_elif")
        for row in (enrollment, self.midterm):
            with self.assertRaises(ProtectedError):
                row.delete()
        self.assertEqual(enrollment.grades.get(assessment=self.midterm).score, 90)


class ConcurrentGradeTests(TransactionTestCase):
    def test_two_sessions_submitting_the_same_blank_grade_create_one_record(self):
        seed()
        offering = CourseOffering.objects.get(course__code="CSE311")
        enrollment = offering.enrollments.get(student__user__username="demo_student")
        assessment = offering.assessments.get(title="Project")
        url = reverse("grade-entry", args=[offering.pk, assessment.pk, enrollment.pk])
        barrier = Barrier(2, timeout=15)

        def submit(score):
            try:
                client = Client()
                client.force_login(offering.instructor.user)
                with connection.cursor() as cursor:
                    cursor.execute("SELECT pg_backend_pid(), current_setting('transaction_isolation')")
                    backend, isolation = cursor.fetchone()
                barrier.wait()
                response = client.post(url, {"score": score})
                return backend, isolation, response.status_code, score, response.content
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(submit, (71, 83)))
        self.assertEqual(len({row[0] for row in results}), 2)
        self.assertEqual({row[1] for row in results}, {"read committed"})
        self.assertCountEqual([row[2] for row in results], [200, 302])
        self.assertIn(b"Grade changed", next(row[4] for row in results if row[2] == 200))
        saved = enrollment.grades.get(assessment=assessment)
        self.assertEqual(saved.score, next(row[3] for row in results if row[2] == 302))
