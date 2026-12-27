from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .models import AcademicTerm, Course, CourseOffering, Department, InstructorProfile, StudentProfile


class GradeEntryTests(TestCase):
    def setUp(self):
        users = get_user_model().objects
        instructors = Group.objects.create(name="Instructor")
        self.teacher = users.create_user(username="teacher")
        self.teacher.groups.add(instructors)
        profile = InstructorProfile.objects.create(user=self.teacher)
        other = users.create_user(username="other")
        other.groups.add(instructors)
        self.other_profile = InstructorProfile.objects.create(user=other)
        self.department = Department.objects.create(code="CSE", name="Computing")
        self.term = AcademicTerm.objects.create(
            code="FALL", name="Fall", start_date=date(2026, 9, 1), end_date=date(2027, 1, 31)
        )
        self.offering = self.make_offering("CSE311", profile)
        self.second = self.make_offering("CSE321", profile)
        self.unassigned = self.make_offering("CSE101", self.other_profile)
        self.assessment = self.offering.assessments.create(title="Midterm", weight=40)
        self.student_group = Group.objects.create(name="Student")
        self.enrollment = self.enroll(self.offering, "S001")
        self.foreign = self.enroll(self.second, "S002")
        self.client.force_login(self.teacher)
        self.roster = reverse("assessment-grades", args=[self.offering.pk, self.assessment.pk])
        self.url = self.entry_url(self.offering, self.assessment, self.enrollment)

    def make_offering(self, code, instructor):
        course = Course.objects.create(department=self.department, code=code, title="Software")
        return CourseOffering.objects.create(course=course, term=self.term, instructor=instructor)

    def enroll(self, offering, number):
        student = get_user_model().objects.create_user(username=number)
        student.groups.add(self.student_group)
        profile = StudentProfile.objects.create(
            user=student, student_number=number, department=self.department
        )
        return offering.enrollments.create(student=profile)

    def entry_url(self, offering, assessment, enrollment):
        return reverse("grade-entry", args=[offering.pk, assessment.pk, enrollment.pk])

    def test_roster_only_shows_enrolled_students_and_distinguishes_zero(self):
        self.assertContains(self.client.get(reverse("assessments", args=[self.offering.pk])), self.roster)
        page = self.client.get(self.roster)
        self.assertContains(page, self.url)
        self.assertContains(page, "S001")
        self.assertNotContains(page, "S002")
        self.assertContains(page, "Not entered")
        self.assertEqual(self.client.post(self.roster, {"score": 90}).status_code, 405)
        self.assertRedirects(self.client.post(self.url, {"score": 0}), self.roster)
        page = self.client.get(self.roster)
        self.assertContains(page, "0.00")
        self.assertNotContains(page, "Not entered")

    def test_create_update_and_stale_submission(self):
        self.assertRedirects(self.client.post(self.url, {"score": "87.25"}), self.roster)
        grade = self.enrollment.grades.get()
        self.assertEqual(grade.score, Decimal("87.25"))
        page = self.client.get(self.url)
        self.assertContains(page, "87.25")
        self.assertEqual(page.context["form"]["original_score"].value(), Decimal("87.25"))
        data = {"score": "100", "original_score": "87.25"}
        self.assertRedirects(self.client.post(self.url, data), self.roster)
        for stale in ({"score": "10"}, {**data, "score": "50"}):
            response = self.client.post(self.url, stale)
            self.assertContains(response, "Grade changed")
        grade.refresh_from_db()
        self.assertEqual(grade.score, Decimal("100"))
        self.assertEqual(self.enrollment.grades.count(), 1)

    def test_bad_scores_leave_existing_grade_unchanged(self):
        grade = self.enrollment.grades.create(assessment=self.assessment, score=80)
        for score in ("", "-0.01", "100.01", "12.345", "NaN", "Infinity"):
            response = self.client.post(self.url, {"score": score, "original_score": 80})
            self.assertIn("score", response.context["form"].errors)
        grade.refresh_from_db()
        self.assertEqual(grade.score, 80)

    def test_database_constraints_and_relationship_validation(self):
        self.enrollment.grades.create(assessment=self.assessment, score=70)
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.enrollment.grades.create(assessment=self.assessment, score=80)
        quiz = self.second.assessments.create(title="Quiz", weight=10)
        for score in (-1, 101):
            with self.assertRaises(IntegrityError), transaction.atomic():
                self.foreign.grades.create(assessment=quiz, score=score)
        with self.assertRaises(ValidationError):
            self.foreign.grades.create(assessment=self.assessment, score=70)

    def test_forged_urls_and_posts_are_denied(self):
        other_assessment = self.unassigned.assessments.create(title="Quiz", weight=10)
        other_enrollment = self.enroll(self.unassigned, "S003")
        for url in (
            self.entry_url(self.offering, self.assessment, self.foreign),
            self.entry_url(self.offering, other_assessment, self.enrollment),
            self.entry_url(self.unassigned, other_assessment, other_enrollment),
        ):
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.post(url, {"score": 45}).status_code, 404)
        foreign_roster = reverse("assessment-grades", args=[self.unassigned.pk, other_assessment.pk])
        self.assertEqual(self.client.get(foreign_roster).status_code, 404)
        self.client.force_login(self.enrollment.student.user)
        self.assertEqual(self.client.get(self.roster).status_code, 403)
        self.assertEqual(self.client.post(self.url, {"score": 45}).status_code, 403)
        self.assertFalse(self.enrollment.grades.exists())

    def test_removed_enrollment_and_reassignment_revoke_access(self):
        self.enrollment.delete()
        self.assertContains(self.client.get(self.roster), "No enrolled students")
        self.assertEqual(self.client.post(self.url, {"score": 45}).status_code, 404)
        self.offering.instructor = self.other_profile
        self.offering.save(update_fields=["instructor"])
        self.assertEqual(self.client.get(self.roster).status_code, 404)

    def test_grade_changes_recalculate_mapped_outcomes_from_current_scores(self):
        outcome = self.offering.learning_outcomes.create(number=1, description="Explain joins")
        self.assessment.mappings.create(learning_outcome=outcome, weight="0.6")
        project = self.offering.assessments.create(title="Project", weight=60)
        project.mappings.create(learning_outcome=outcome, weight="0.4")
        self.assertContains(self.client.get(self.url), "No data")
        self.client.post(self.url, {"score": 90})
        self.assertContains(self.client.get(self.url), "90.0")
        self.assertContains(self.client.get(self.url), "1 of 2")
        self.client.post(self.entry_url(self.offering, project, self.enrollment), {"score": 80})
        self.assertContains(self.client.get(self.url), "86.0")
        self.client.post(self.url, {"score": 0, "original_score": 90})
        self.assertContains(self.client.get(self.url), "32.0")

    def test_preview_excludes_other_students_and_preserves_zero(self):
        outcome = self.offering.learning_outcomes.create(number=1, description="Explain joins")
        self.assessment.mappings.create(learning_outcome=outcome, weight=1)
        other = self.enroll(self.offering, "S004")
        other.grades.create(assessment=self.assessment, score=95)
        self.assertContains(self.client.get(self.url), "No data")
        self.client.post(self.url, {"score": 0})
        page = self.client.get(self.url)
        self.assertContains(page, "0.0")
        self.assertNotContains(page, "95.0")
        self.assertNotContains(page, "No data")
