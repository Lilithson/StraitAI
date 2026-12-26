from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .models import AcademicTerm, Course, CourseOffering, Department, InstructorProfile


class ProgramMappingTests(TestCase):
    def setUp(self):
        users = get_user_model().objects
        self.head = users.create_user(username="head")
        self.department = Department.objects.create(code="CSE", name="Computing", head=self.head)
        self.other = Department.objects.create(code="BIO", name="Biology")
        self.po = self.department.program_outcomes.create(number=1, wording="Solve problems")
        self.foreign_po = self.other.program_outcomes.create(number=1, wording="Study cells")
        self.term = AcademicTerm.objects.create(
            code="FALL", name="Fall", start_date=date(2026, 9, 1), end_date=date(2027, 1, 31)
        )
        group = Group.objects.create(name="Instructor")
        self.instructor = users.create_user(username="instructor")
        self.instructor.groups.add(group)
        self.profile = InstructorProfile.objects.create(user=self.instructor)
        other = users.create_user(username="other")
        other.groups.add(group)
        self.offering = self.make_offering(self.department, self.profile, "CSE311")
        self.unassigned = self.make_offering(
            self.department, InstructorProfile.objects.create(user=other), "CSE321"
        )
        self.lo = self.offering.learning_outcomes.create(number=1, description="Explain joins")
        self.foreign_lo = self.unassigned.learning_outcomes.create(number=1, description="Test code")
        self.client.force_login(self.instructor)
        self.url = reverse("program-mappings", args=[self.offering.pk])
        self.review = reverse("department-mappings", args=[self.department.pk])
        self.data = {"learning_outcome": self.lo.pk, "program_outcome": self.po.pk, "weight": 1}

    def make_offering(self, department, instructor, code):
        course = Course.objects.create(department=department, code=code, title="Software")
        return CourseOffering.objects.create(course=course, term=self.term, instructor=instructor)

    def test_instructor_creates_and_edits_mapping_at_scale_boundaries(self):
        self.assertContains(self.client.get(reverse("instructor-dashboard")), self.url)
        self.assertRedirects(self.client.post(self.url, self.data), self.url)
        mapping = self.lo.program_mappings.get()
        self.assertEqual(mapping.weight, 1)
        edit = reverse("program-mapping-edit", args=[self.offering.pk, mapping.pk])
        self.assertRedirects(self.client.post(edit, {**self.data, "weight": 5}), self.url)
        mapping.refresh_from_db()
        self.assertEqual(mapping.weight, 5)
        self.assertContains(self.client.get(self.url), "Solve problems")

    def test_invalid_weights_fail_in_form_and_database(self):
        for weight in (0, 6, -1, "2.5", ""):
            response = self.client.post(self.url, {**self.data, "weight": weight})
            self.assertIn("weight", response.context["form"].errors)
        for weight in (0, 6):
            with self.assertRaises(IntegrityError), transaction.atomic():
                self.lo.program_mappings.create(program_outcome=self.po, weight=weight)
        self.assertFalse(self.lo.program_mappings.exists())

    def test_duplicate_pair_is_rejected_and_distinct_pairs_are_allowed(self):
        self.client.post(self.url, self.data)
        response = self.client.post(self.url, {**self.data, "weight": 3})
        self.assertTrue(response.context["form"].errors)
        self.assertEqual(self.lo.program_mappings.get().weight, 1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.lo.program_mappings.create(program_outcome=self.po, weight=3)
        second = self.department.program_outcomes.create(number=2, wording="Design systems")
        self.assertRedirects(self.client.post(self.url, {**self.data, "program_outcome": second.pk}), self.url)
        self.assertEqual(self.lo.program_mappings.count(), 2)

    def test_choices_and_posts_are_scoped_to_offering_and_department(self):
        page = self.client.get(self.url)
        self.assertContains(page, "Explain joins")
        self.assertContains(page, "Solve problems")
        self.assertNotContains(page, "Study cells")
        self.assertNotContains(page, "Test code")
        for field, value in (("learning_outcome", self.foreign_lo.pk), ("program_outcome", self.foreign_po.pk)):
            response = self.client.post(self.url, {**self.data, field: value})
            self.assertIn(field, response.context["form"].errors)
        with self.assertRaises(ValidationError):
            self.lo.program_mappings.create(program_outcome=self.foreign_po, weight=2)
        self.assertFalse(self.lo.program_mappings.exists())
        self.assertFalse(self.foreign_lo.program_mappings.exists())

    def test_forged_offering_and_mapping_urls_are_denied(self):
        mapping = self.foreign_lo.program_mappings.create(program_outcome=self.po, weight=3)
        for url in (
            reverse("program-mappings", args=[self.unassigned.pk]),
            reverse("program-mapping-edit", args=[self.offering.pk, mapping.pk]),
        ):
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.post(url, self.data).status_code, 404)
        self.instructor.groups.clear()
        self.assertEqual(self.client.post(self.url, self.data).status_code, 403)
        mapping.refresh_from_db()
        self.assertEqual(mapping.weight, 3)

    def test_empty_states_link_to_setup_or_department_head(self):
        self.lo.delete()
        page = self.client.get(self.url)
        self.assertContains(page, reverse("learning-outcomes", args=[self.offering.pk]))
        self.assertNotContains(page, "Save mapping")
        self.offering.learning_outcomes.create(number=1, description="Explain joins")
        self.po.delete()
        page = self.client.get(self.url)
        self.assertContains(page, "Contact your department head")
        self.assertNotContains(page, "Save mapping")
        self.client.force_login(self.head)
        self.assertContains(self.client.get(self.review), "No program outcome mappings yet")

    def test_reassignment_revokes_access_to_existing_mappings(self):
        mapping = self.lo.program_mappings.create(program_outcome=self.po, weight=3)
        edit = reverse("program-mapping-edit", args=[self.offering.pk, mapping.pk])
        self.offering.instructor = self.unassigned.instructor
        self.offering.save(update_fields=["instructor"])
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.client.post(edit, self.data).status_code, 404)
        mapping.refresh_from_db()
        self.assertEqual(mapping.weight, 3)
        self.client.force_login(self.unassigned.instructor.user)
        self.assertContains(self.client.get(edit), "Explain joins")

    def test_department_review_is_read_only_and_scoped(self):
        self.lo.program_mappings.create(program_outcome=self.po, weight=4)
        self.foreign_lo.program_mappings.create(program_outcome=self.po, weight=2)
        foreign = self.make_offering(self.other, self.profile, "BIO101")
        foreign_lo = foreign.learning_outcomes.create(number=1, description="Biology lab")
        foreign_lo.program_mappings.create(program_outcome=self.foreign_po, weight=5)
        self.assertEqual(self.client.get(self.review).status_code, 404)
        self.client.force_login(self.head)
        self.assertContains(self.client.get(reverse("department-dashboard")), self.review)
        page = self.client.get(self.review)
        for label in ("CSE311", "CSE321", "Fall", "Explain joins", "Solve problems", "Test code"):
            self.assertContains(page, label)
        self.assertNotContains(page, "Biology lab")
        self.assertNotContains(page, "BIO101")
        self.assertEqual(self.client.post(self.review, self.data).status_code, 405)
        self.assertEqual(self.client.get(reverse("department-mappings", args=[self.other.pk])).status_code, 404)
        self.assertEqual(self.client.post(self.url, self.data).status_code, 403)
