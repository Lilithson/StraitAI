from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from .catalog import OFFICIAL_OUTCOMES
from .models import (
    AcademicTerm,
    Course,
    CourseOffering,
    Department,
    Enrollment,
    InstructorProfile,
    StudentProfile,
)


class StudentEnrollmentVisibilityTests(TestCase):
    def setUp(self):
        users = get_user_model().objects
        group = Group.objects.create(name="Student")
        self.student = users.create_user(username="student")
        other = users.create_user(username="other")
        self.student.groups.add(group)
        other.groups.add(group)
        department = Department.objects.create(code="CSE", name="Computer Engineering")
        self.profile = StudentProfile.objects.create(
            user=self.student, student_number="S001", department=department
        )
        other_profile = StudentProfile.objects.create(
            user=other, student_number="S002", department=department
        )
        instructor = users.create_user(username="teacher")
        instructor.groups.add(Group.objects.create(name="Instructor"))
        teacher = InstructorProfile.objects.create(user=instructor)
        term = AcademicTerm.objects.create(
            code="FALL", name="Fall 2026", start_date=date(2026, 9, 1), end_date=date(2027, 1, 31)
        )
        for profile, code, title in (
            (self.profile, "CSE311", "Software"),
            (other_profile, "CSE321", "Data Systems"),
        ):
            course = Course.objects.create(department=department, code=code, title=title)
            offering = CourseOffering.objects.create(course=course, term=term, instructor=teacher)
            Enrollment.objects.create(student=profile, offering=offering)
        self.client.force_login(self.student)

    def test_dashboard_shows_only_own_courses_and_terms(self):
        response = self.client.get(reverse("student-dashboard"), {"student": "S002"})
        self.assertContains(response, "CSE311")
        self.assertContains(response, "Software")
        self.assertContains(response, "Fall 2026")
        self.assertNotContains(response, "CSE321")
        self.assertNotContains(response, "Data Systems")

    def test_removed_enrollment_disappears_from_dashboard(self):
        Enrollment.objects.get(student=self.profile).delete()
        response = self.client.get(reverse("student-dashboard"))
        self.assertNotContains(response, "CSE311")
        self.assertContains(response, "No enrolled courses.")

    def test_dashboard_shows_own_grades_and_distinguishes_missing_from_zero(self):
        enrollment = self.profile.enrollments.get()
        offering = enrollment.offering
        midterm = offering.assessments.create(title="Midterm", weight=40)
        offering.assessments.create(title="Project", weight=60)
        enrollment.grades.create(assessment=midterm, score=0)
        other = StudentProfile.objects.get(student_number="S002")
        other.enrollments.create(offering=offering).grades.create(assessment=midterm, score=97)
        response = self.client.get(reverse("student-dashboard"), {"student": other.pk})
        self.assertContains(response, "Midterm")
        self.assertContains(response, "Project")
        self.assertContains(response, "0.00")
        self.assertContains(response, "Not entered")
        self.assertNotContains(response, "97.00")
        self.assertNotContains(response, "S002")

    def test_all_program_outcomes_show_current_scores_and_coverage(self):
        department = self.profile.department
        for number, wording in enumerate(OFFICIAL_OUTCOMES, start=1):
            department.program_outcomes.create(number=number, wording=wording)
        enrollment = self.profile.enrollments.get()
        offering = enrollment.offering
        outcome = offering.learning_outcomes.create(number=1, description="Explain joins")
        assessment = offering.assessments.create(title="Midterm", weight=40)
        assessment.mappings.create(learning_outcome=outcome, weight=1)
        outcome.program_mappings.create(program_outcome=department.program_outcomes.get(number=1), weight=3)
        enrollment.grades.create(assessment=assessment, score=83.5)
        response = self.client.get(reverse("student-dashboard"))
        self.assertContains(response, "83.5")
        self.assertContains(response, "Explain joins")
        self.assertContains(response, "No data", count=10)
        for number, wording in enumerate(OFFICIAL_OUTCOMES, start=1):
            self.assertContains(response, f"PO {number}</strong>")
            self.assertContains(response, wording)

    def test_term_filter_only_uses_own_enrollments(self):
        offering = self.profile.enrollments.get().offering
        spring = AcademicTerm.objects.create(
            code="SPRING", name="Spring 2027", start_date=date(2027, 2, 1), end_date=date(2027, 6, 30)
        )
        repeat = offering.course.offerings.create(term=spring, instructor=offering.instructor)
        self.profile.enrollments.create(offering=repeat)
        repeat.assessments.create(title="Spring project", weight=100)
        response = self.client.get(reverse("student-dashboard"), {"term": spring.pk})
        self.assertContains(response, "Spring project")
        self.assertNotContains(response, "Data Systems")
        self.assertEqual(list(response.context["enrollments"]), [self.profile.enrollments.get(offering=repeat)])
        self.assertContains(response, 'aria-label="Student navigation"')
        self.assertContains(response, 'for="term"')
        self.assertContains(response, 'href="#program-outcomes"')
        self.assertContains(response, 'href="#courses"')

    def test_dashboard_without_catalog_or_assessments_has_clear_empty_states(self):
        response = self.client.get(reverse("student-dashboard"))
        self.assertContains(response, "No assessments yet")
        self.assertContains(response, "No program outcomes are configured")
        self.assertContains(response, reverse("student-outcomes"))
