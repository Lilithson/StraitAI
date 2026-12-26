from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .models import AcademicTerm, Course, CourseOffering, Department, InstructorProfile


class AssessmentTests(TestCase):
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
        self.outcome = self.offering.learning_outcomes.create(number=1, description="Explain joins")
        self.foreign_outcome = self.second.learning_outcomes.create(number=1, description="Test code")
        self.client.force_login(self.instructor)
        self.url = reverse("assessments", args=[self.offering.pk])
        self.data = {"title": "Midterm", "weight": "40"}

    def make_offering(self, department, term, instructor, code):
        course = Course.objects.create(department=department, code=code, title="Software")
        return CourseOffering.objects.create(course=course, term=term, instructor=instructor)

    def create_assessment(self):
        return self.offering.assessments.create(**self.data)

    def mapping_url(self, assessment):
        return reverse("assessment-mappings", args=[self.offering.pk, assessment.pk])

    def test_create_and_edit_assessment_from_dashboard(self):
        self.assertContains(self.client.get(reverse("instructor-dashboard")), self.url)
        self.assertRedirects(self.client.post(self.url, self.data), self.url)
        assessment = self.offering.assessments.get()
        self.assertContains(self.client.get(self.url), self.mapping_url(assessment))
        edit = reverse("assessment-edit", args=[self.offering.pk, assessment.pk])
        self.assertRedirects(self.client.post(edit, {**self.data, "weight": "60"}), self.url)
        assessment.refresh_from_db()
        self.assertEqual(assessment.weight, Decimal("60"))

    def test_mapping_weights_are_independent_and_editable(self):
        assessment = self.create_assessment()
        url = self.mapping_url(assessment)
        data = {"learning_outcome": self.outcome.pk, "weight": "0.125"}
        self.assertRedirects(self.client.post(url, data), url)
        mapping = assessment.mappings.get()
        self.assertEqual(mapping.weight, Decimal("0.125"))
        edit = reverse("assessment-mapping-edit", args=[self.offering.pk, assessment.pk, mapping.pk])
        self.assertRedirects(self.client.post(edit, {**data, "weight": "2.5"}), url)
        mapping.refresh_from_db()
        self.assertEqual(mapping.weight, Decimal("2.5"))
        assessment.refresh_from_db()
        self.assertEqual(assessment.weight, Decimal("40"))
        self.assertContains(self.client.get(url), "Explain joins")

    def test_invalid_weights_are_rejected_for_both_records(self):
        assessment = self.create_assessment()
        for weight in ("0", "-1", "101", "NaN", "0.00001", ""):
            with self.subTest(weight=weight):
                response = self.client.post(self.url, {"title": "Quiz", "weight": weight})
                self.assertIn("weight", response.context["form"].errors)
                response = self.client.post(
                    self.mapping_url(assessment), {"learning_outcome": self.outcome.pk, "weight": weight}
                )
                self.assertIn("weight", response.context["form"].errors)
        self.assertEqual(self.offering.assessments.count(), 1)
        self.assertFalse(assessment.mappings.exists())

    def test_cross_offering_mapping_is_rejected_in_form_and_model(self):
        assessment = self.create_assessment()
        url = self.mapping_url(assessment)
        self.assertNotContains(self.client.get(url), "Test code")
        response = self.client.post(url, {"learning_outcome": self.foreign_outcome.pk, "weight": 1})
        self.assertIn("learning_outcome", response.context["form"].errors)
        with self.assertRaises(ValidationError):
            assessment.mappings.create(learning_outcome=self.foreign_outcome, weight=1)
        self.assertFalse(assessment.mappings.exists())

    def test_duplicate_pairs_are_rejected_without_overwriting_weight(self):
        assessment = self.create_assessment()
        assessment.mappings.create(learning_outcome=self.outcome, weight=1)
        response = self.client.post(
            self.mapping_url(assessment), {"learning_outcome": self.outcome.pk, "weight": 2}
        )
        self.assertIn("learning_outcome", response.context["form"].errors)
        self.assertEqual(assessment.mappings.get().weight, 1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            assessment.mappings.create(learning_outcome=self.outcome, weight=2)

    def test_direct_urls_and_posts_are_scoped_to_instructor_and_offering(self):
        assessment = self.create_assessment()
        foreign = self.unassigned.assessments.create(**self.data)
        for url in (
            reverse("assessments", args=[self.unassigned.pk]),
            reverse("assessment-edit", args=[self.unassigned.pk, foreign.pk]),
            self.mapping_url(foreign),
            reverse("assessment-mappings", args=[self.second.pk, assessment.pk]),
        ):
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.post(url, self.data).status_code, 404)
        self.instructor.groups.clear()
        self.assertEqual(self.client.post(self.url, self.data).status_code, 403)
        self.assertEqual(self.client.get(self.mapping_url(assessment)).status_code, 403)

    def test_duplicate_title_and_invalid_database_weights(self):
        assessment = self.create_assessment()
        response = self.client.post(self.url, self.data)
        self.assertIn("title", response.context["form"].errors)
        self.assertEqual(self.offering.assessments.count(), 1)
        for weight in (0, -1, 101):
            with self.assertRaises(IntegrityError), transaction.atomic():
                self.offering.assessments.create(title="Quiz", weight=weight)
            with self.assertRaises(IntegrityError), transaction.atomic():
                assessment.mappings.create(learning_outcome=self.outcome, weight=weight)

    def test_mapping_edit_cannot_target_another_assessment(self):
        assessment = self.create_assessment()
        mapping = assessment.mappings.create(learning_outcome=self.outcome, weight=1)
        other = self.offering.assessments.create(title="Project", weight=60)
        url = reverse("assessment-mapping-edit", args=[self.offering.pk, other.pk, mapping.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url, {"learning_outcome": self.outcome.pk, "weight": 3}).status_code, 404)
        mapping.refresh_from_db()
        self.assertEqual(mapping.weight, 1)

    def test_empty_offering_links_to_learning_outcome_setup(self):
        self.outcome.delete()
        response = self.client.get(self.mapping_url(self.create_assessment()))
        self.assertContains(response, reverse("learning-outcomes", args=[self.offering.pk]))
        self.assertNotContains(response, "Save mapping")
