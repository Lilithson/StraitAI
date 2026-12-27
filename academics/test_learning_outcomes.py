from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .models import AcademicTerm, Course, CourseOffering, Department, InstructorProfile


class LearningOutcomeTests(TestCase):
    def setUp(self):
        group = Group.objects.create(name="Instructor")
        department = Department.objects.create(code="CSE", name="Computer Engineering")
        term = AcademicTerm.objects.create(
            code="FALL", name="Fall", start_date=date(2026, 9, 1), end_date=date(2027, 1, 31)
        )
        self.instructor = get_user_model().objects.create_user(username="instructor")
        self.instructor.groups.add(group)
        profile = InstructorProfile.objects.create(user=self.instructor)
        other = get_user_model().objects.create_user(username="other")
        other.groups.add(group)
        other_profile = InstructorProfile.objects.create(user=other)
        self.offering = self.make_offering(department, term, profile, "CSE311")
        self.second = self.make_offering(department, term, profile, "CSE321")
        self.unassigned = self.make_offering(department, term, other_profile, "CSE101")
        self.client.force_login(self.instructor)
        self.url = reverse("learning-outcomes", args=[self.offering.pk])
        self.data = {"number": 1, "description": "Explain relational constraints"}

    def make_offering(self, department, term, instructor, code):
        course = Course.objects.create(department=department, code=code, title="Software")
        return CourseOffering.objects.create(course=course, term=term, instructor=instructor)

    def test_dashboard_lists_only_assigned_offerings(self):
        response = self.client.get(reverse("instructor-dashboard"))
        self.assertContains(response, self.url)
        self.assertNotContains(response, self.unassigned.course.code)

    def test_create_and_edit_in_assigned_offering(self):
        self.assertRedirects(self.client.post(self.url, self.data), self.url)
        outcome = self.offering.learning_outcomes.get()
        edit = reverse("learning-outcome-edit", args=[self.offering.pk, outcome.pk])
        self.assertContains(self.client.get(edit), self.data["description"])
        self.assertRedirects(self.client.post(edit, {**self.data, "description": "Revised"}), self.url)
        self.assertContains(self.client.get(self.url), "Revised")

    def test_numbers_are_unique_per_offering(self):
        self.client.post(self.url, self.data)
        duplicate = self.client.post(self.url, self.data)
        self.assertIn("number", duplicate.context["form"].errors)
        self.assertContains(duplicate, self.data["description"])
        self.assertEqual(self.offering.learning_outcomes.count(), 1)
        second_url = reverse("learning-outcomes", args=[self.second.pk])
        self.assertRedirects(self.client.post(second_url, self.data), second_url)
        self.assertEqual(self.second.learning_outcomes.count(), 1)

    def test_invalid_fields_do_not_create_outcomes(self):
        for data in ({"number": 0, "description": "Valid"}, {"number": 1, "description": " "}):
            response = self.client.post(self.url, data)
            self.assertTrue(response.context["form"].errors)
        self.assertFalse(self.offering.learning_outcomes.exists())

    def test_duplicate_edit_preserves_original_and_database_enforces_uniqueness(self):
        outcomes = self.offering.learning_outcomes
        outcomes.create(**self.data)
        other = outcomes.create(number=2, description="Explain joins")
        edit = reverse("learning-outcome-edit", args=[self.offering.pk, other.pk])
        response = self.client.post(edit, self.data)
        self.assertIn("number", response.context["form"].errors)
        other.refresh_from_db()
        self.assertEqual((other.number, other.description), (2, "Explain joins"))
        with self.assertRaises(IntegrityError), transaction.atomic():
            outcomes.create(**self.data)

    def test_reassignment_revokes_access_to_existing_outcome(self):
        outcome = self.offering.learning_outcomes.create(**self.data)
        edit = reverse("learning-outcome-edit", args=[self.offering.pk, outcome.pk])
        self.offering.instructor = self.unassigned.instructor
        self.offering.save(update_fields=["instructor"])
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.client.post(edit, {**self.data, "description": "Forged"}).status_code, 404)
        outcome.refresh_from_db()
        self.assertEqual(outcome.description, self.data["description"])

    def test_offering_and_outcome_cannot_be_forged(self):
        self.client.post(self.url, self.data)
        outcome = self.offering.learning_outcomes.get()
        denied = reverse("learning-outcomes", args=[self.unassigned.pk])
        mismatched = reverse("learning-outcome-edit", args=[self.second.pk, outcome.pk])
        for url in (denied, mismatched):
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.post(url, {**self.data, "description": "Forged"}).status_code, 404)
        outcome.refresh_from_db()
        self.assertEqual(outcome.description, self.data["description"])
        self.assertFalse(self.unassigned.learning_outcomes.exists())

    def test_removed_role_blocks_access(self):
        self.instructor.groups.clear()
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.post(self.url, self.data).status_code, 403)
