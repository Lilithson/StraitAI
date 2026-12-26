from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase

from academics.models import (
    AcademicTerm, Course, CourseOffering, Department, Enrollment, InstructorProfile, StudentProfile,
)


class EnrollmentModelTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.student_group, _ = Group.objects.get_or_create(name="Student")
        self.instructor_group, _ = Group.objects.get_or_create(name="Instructor")
        self.head = user_model.objects.create_user(username="head", is_staff=True)
        self.other_head = user_model.objects.create_user(username="other-head", is_staff=True)
        self.department = Department.objects.create(code="CSE", name="Computer Engineering", head=self.head)
        self.other_department = Department.objects.create(code="BIO", name="Biomedical Engineering", head=self.other_head)
        self.student_user = user_model.objects.create_user(username="student", is_active=True)
        self.student_user.groups.add(self.student_group)
        self.student = StudentProfile.objects.create(
            user=self.student_user, student_number="S001", department=self.department
        )
        other_user = user_model.objects.create_user(username="other-student")
        other_user.groups.add(self.student_group)
        self.other_student = StudentProfile.objects.create(
            user=other_user, student_number="S002", department=self.other_department
        )
        self.instructor_user = user_model.objects.create_user(username="instructor", is_active=True)
        self.instructor_user.groups.add(self.instructor_group)
        self.instructor = InstructorProfile.objects.create(user=self.instructor_user)
        self.term = AcademicTerm.objects.create(code="FALL-2026", name="Fall 2026", start_date=date(2026, 9, 1), end_date=date(2027, 1, 31))
        self.course = Course.objects.create(department=self.department, code="CSE311", title="Software")
        self.offering = CourseOffering.objects.create(course=self.course, term=self.term, instructor=self.instructor)
        other_course = Course.objects.create(department=self.other_department, code="BIO101", title="Biology")
        self.other_offering = CourseOffering.objects.create(
            course=other_course, term=self.term, instructor=self.instructor
        )

    def test_create_and_remove_enrollment(self):
        enrollment = Enrollment.objects.create(student=self.student, offering=self.offering)
        enrollment.delete()
        self.assertFalse(Enrollment.objects.exists())

    def test_duplicate_student_offering_pair_is_rejected(self):
        Enrollment.objects.create(student=self.student, offering=self.offering)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Enrollment.objects.create(student=self.student, offering=self.offering)

    def test_inactive_user_or_missing_student_group_is_invalid(self):
        self.student_user.is_active = False
        self.student_user.save(update_fields=("is_active",))
        with self.assertRaises(ValidationError):
            Enrollment(student=self.student, offering=self.offering).full_clean()

        self.student_user.is_active = True
        self.student_user.save(update_fields=("is_active",))
        self.student_user.groups.remove(self.student_group)
        with self.assertRaises(ValidationError):
            Enrollment(student=self.student, offering=self.offering).full_clean()

    def test_student_must_belong_to_offering_department(self):
        with self.assertRaises(ValidationError):
            Enrollment(student=self.other_student, offering=self.offering).full_clean()

    def test_referenced_student_and_offering_are_protected(self):
        Enrollment.objects.create(student=self.student, offering=self.offering)
        with self.assertRaises(ProtectedError):
            self.student.delete()
        with self.assertRaises(ProtectedError):
            self.offering.delete()

    def test_enrollment_admin_limits_student_and_offering_choices(self):
        self.client.force_login(self.head)
        response = self.client.get("/admin/academics/enrollment/add/")
        self.assertContains(response, "S001")
        self.assertContains(response, "CSE311")
        self.assertNotContains(response, "S002")
        self.assertNotContains(response, "BIO101")
        self.assertEqual(self.client.get("/admin/academics/studentprofile/").status_code, 403)

    def test_enrollment_admin_lists_only_owned_department(self):
        Enrollment.objects.create(student=self.student, offering=self.offering)
        foreign = Enrollment.objects.create(student=self.other_student, offering=self.other_offering)
        self.client.force_login(self.head)
        response = self.client.get("/admin/academics/enrollment/")
        self.assertContains(response, "S001")
        self.assertNotContains(response, "S002")
        self.client.post(f"/admin/academics/enrollment/{foreign.pk}/delete/", {"post": "yes"})
        self.assertTrue(Enrollment.objects.filter(pk=foreign.pk).exists())

    def test_enrollment_admin_rejects_other_department_on_post(self):
        self.client.force_login(self.head)
        for student, offering in (
            (self.student, self.other_offering),
            (self.other_student, self.offering),
            (self.other_student, self.other_offering),
        ):
            with self.subTest(student=student, offering=offering):
                response = self.client.post(
                    "/admin/academics/enrollment/add/",
                    {"student": student.pk, "offering": offering.pk, "_save": "Save"},
                )
                self.assertEqual(response.status_code, 200)
                self.assertFalse(Enrollment.objects.exists())

    def test_department_head_can_add_and_remove_enrollment(self):
        self.client.force_login(self.head)
        response = self.client.post(
            "/admin/academics/enrollment/add/",
            {"student": self.student.pk, "offering": self.offering.pk, "_save": "Save"},
        )
        self.assertEqual(response.status_code, 302)
        enrollment = Enrollment.objects.get(student=self.student, offering=self.offering)
        response = self.client.post(
            f"/admin/academics/enrollment/{enrollment.pk}/delete/",
            {"post": "yes"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Enrollment.objects.filter(pk=enrollment.pk).exists())

    def test_duplicate_enrollment_form_is_rejected(self):
        Enrollment.objects.create(student=self.student, offering=self.offering)
        self.client.force_login(self.head)
        response = self.client.post(
            "/admin/academics/enrollment/add/",
            {"student": self.student.pk, "offering": self.offering.pk, "_save": "Save"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Enrollment.objects.count(), 1)
