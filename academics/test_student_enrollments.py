from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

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
