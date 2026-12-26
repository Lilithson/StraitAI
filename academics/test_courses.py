from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from django.urls import reverse

from .models import AcademicTerm, Course, CourseOffering, Department, InstructorProfile


class CourseOfferingTests(TestCase):
    def setUp(self):
        users = get_user_model().objects
        self.head = users.create_user(username="head", is_staff=True)
        self.department = Department.objects.create(code="CSE", name="Computer Engineering", head=self.head)
        self.other = Department.objects.create(code="BIO", name="Biology")
        self.term = AcademicTerm.objects.create(
            code="FALL", name="Fall", start_date=date(2026, 9, 1), end_date=date(2027, 1, 31)
        )
        self.instructor = users.create_user(username="instructor")
        self.instructor.groups.add(Group.objects.create(name="Instructor"))
        self.profile = InstructorProfile.objects.create(user=self.instructor)
        self.client.force_login(self.head)

    def test_head_creates_course_and_assigns_instructor(self):
        response = self.client.post(reverse("admin:academics_course_add"), {
            "department": self.department.pk, "code": "CSE311", "title": "Software",
        })
        self.assertEqual(response.status_code, 302)
        course = Course.objects.get()
        self.assertEqual(course.department, self.department)
        data = {"course": course.pk, "term": self.term.pk, "instructor": self.profile.pk}
        response = self.client.post(reverse("admin:academics_courseoffering_add"), data)
        self.assertEqual(response.status_code, 302)
        offering = CourseOffering.objects.get()
        self.assertEqual((offering.course, offering.term, offering.instructor),
                         (course, self.term, self.profile))
        duplicate = self.client.post(reverse("admin:academics_courseoffering_add"), data)
        self.assertEqual(duplicate.status_code, 200)
        self.assertTrue(duplicate.context["adminform"].form.errors)
        self.assertEqual(CourseOffering.objects.count(), 1)

    def test_database_constraints_and_protected_references(self):
        course = Course.objects.create(department=self.department, code="CSE311", title="Software")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Course.objects.create(department=self.department, code=course.code, title="Duplicate")
        Course.objects.create(department=self.other, code=course.code, title="Another course")
        data = {"course": course, "term": self.term, "instructor": self.profile}
        CourseOffering.objects.create(**data)
        with self.assertRaises(IntegrityError), transaction.atomic():
            CourseOffering.objects.create(**data)
        for record in (course, self.term, self.profile, self.instructor, self.department):
            with self.subTest(record=record), self.assertRaises(ProtectedError):
                record.delete()

    def test_head_can_reassign_instructor_without_moving_the_offering(self):
        course = Course.objects.create(department=self.department, code="CSE311", title="Software")
        other = Course.objects.create(department=self.other, code="BIO201", title="Genetics")
        offering = CourseOffering.objects.create(course=course, term=self.term, instructor=self.profile)
        new_user = get_user_model().objects.create_user(username="replacement")
        new_user.groups.add(Group.objects.get(name="Instructor"))
        replacement = InstructorProfile.objects.create(user=new_user)
        response = self.client.post(
            reverse("admin:academics_courseoffering_change", args=[offering.pk]),
            {"course": other.pk, "term": self.term.pk, "instructor": replacement.pk},
        )
        self.assertEqual(response.status_code, 302)
        offering.refresh_from_db()
        self.assertEqual(offering.course, course)
        self.assertEqual(offering.instructor, replacement)

    def test_head_cannot_access_or_assign_another_departments_course(self):
        course = Course.objects.create(department=self.other, code="BIO201", title="Genetics")
        offering = CourseOffering.objects.create(course=course, term=self.term, instructor=self.profile)
        for model, record in (("course", course), ("courseoffering", offering)):
            listing = self.client.get(reverse(f"admin:academics_{model}_changelist"))
            self.assertNotContains(listing, "BIO201")
            self.assertNotContains(listing, "Biology")
            url = reverse(f"admin:academics_{model}_change", args=[record.pk])
            self.assertIn(self.client.get(url).status_code, (302, 403, 404))
            self.assertIn(self.client.post(url, {"title": "Changed"}).status_code, (302, 403, 404))
        response = self.client.post(reverse("admin:academics_course_add"), {
            "department": self.other.pk, "code": "BIO301", "title": "Forged",
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Course.objects.count(), 1)
        response = self.client.post(reverse("admin:academics_courseoffering_add"), {
            "course": course.pk, "term": self.term.pk, "instructor": self.profile.pk,
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn("course", response.context["adminform"].form.errors)
        course.refresh_from_db()
        self.assertEqual(course.title, "Genetics")

    def test_inactive_or_unqualified_instructors_cannot_be_assigned(self):
        course = Course.objects.create(department=self.department, code="CSE311", title="Software")
        for inactive in (False, True):
            with self.subTest(inactive=inactive):
                self.instructor.is_active = not inactive
                self.instructor.save(update_fields=["is_active"])
                if not inactive:
                    self.instructor.groups.clear()
                else:
                    self.instructor.groups.add(Group.objects.get(name="Instructor"))
                with self.assertRaises(ValidationError) as error:
                    CourseOffering(course=course, term=self.term, instructor=self.profile).full_clean()
                self.assertIn("instructor", error.exception.error_dict)
                response = self.client.post(reverse("admin:academics_courseoffering_add"), {
                    "course": course.pk, "term": self.term.pk, "instructor": self.profile.pk,
                })
                self.assertEqual(response.status_code, 200)
                self.assertIn("instructor", response.context["adminform"].form.errors)
                self.assertFalse(CourseOffering.objects.exists())

    def test_unassigned_staff_cannot_manage_courses(self):
        staff = get_user_model().objects.create_user(username="staff", is_staff=True)
        self.client.force_login(staff)
        for model in ("course", "courseoffering", "instructorprofile"):
            for action in ("add", "changelist"):
                response = self.client.get(reverse(f"admin:academics_{model}_{action}"))
                self.assertEqual(response.status_code, 403)
