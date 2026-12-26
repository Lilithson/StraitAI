from datetime import date

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from academics.models import AcademicTerm, Department, ProgramOutcome


class AcademicTermTests(TestCase):
    def test_term_requires_end_after_start(self):
        term = AcademicTerm(code="FALL-2026", name="Fall 2026",
                            start_date=date(2026, 9, 1), end_date=date(2026, 8, 31))
        with self.assertRaises(ValidationError):
            term.full_clean()

    def test_term_rejects_duplicate_code(self):
        AcademicTerm.objects.create(code="FALL-2026", name="Fall", start_date=date(2026, 9, 1),
                                    end_date=date(2027, 1, 31))
        with self.assertRaises(IntegrityError), transaction.atomic():
            AcademicTerm.objects.create(code="FALL-2026", name="Duplicate",
                                        start_date=date(2026, 9, 1), end_date=date(2027, 1, 31))


class ProgramOutcomeTests(TestCase):
    def setUp(self):
        self.department = Department.objects.create(code="CSE", name="Computer Engineering")

    def test_number_must_be_between_one_and_eleven(self):
        for number in (0, 12):
            outcome = ProgramOutcome(department=self.department, number=number, wording="Outcome")
            with self.subTest(number=number), self.assertRaises(ValidationError):
                outcome.full_clean()

    def test_department_and_number_are_unique(self):
        ProgramOutcome.objects.create(department=self.department, number=1, wording="Outcome one")
        with self.assertRaises(IntegrityError), transaction.atomic():
            ProgramOutcome.objects.create(department=self.department, number=1, wording="Duplicate")

    def test_department_reference_is_protected(self):
        ProgramOutcome.objects.create(department=self.department, number=1, wording="Outcome one")
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.department.delete()


class DepartmentAdminTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="head", email="head@example.test", password="safe-test-password", is_staff=True
        )
        self.department = Department.objects.create(
            code="CSE", name="Computer Engineering", head=self.user
        )
        self.client.force_login(self.user)

    def test_department_head_can_maintain_terms_and_outcomes(self):
        self.assertEqual(self.client.get("/admin/academics/academicterm/").status_code, 200)
        self.assertEqual(self.client.get("/admin/academics/programoutcome/").status_code, 200)
        self.assertEqual(self.client.get("/admin/academics/department/").status_code, 200)
        self.assertEqual(self.client.get("/admin/academics/academicterm/add/").status_code, 200)

    def test_outcome_admin_rejects_number_outside_range(self):
        response = self.client.post("/admin/academics/programoutcome/add/", {
            "department": self.department.pk, "number": 12, "wording": "Invalid",
            "_save": "Save",
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(ProgramOutcome.objects.exists())

    def test_head_can_only_access_own_department_outcomes(self):
        other = Department.objects.create(code="BIO", name="Biomedical Engineering")
        other_outcome = ProgramOutcome.objects.create(
            department=other, number=1, wording="Other department outcome"
        )
        self.assertIn(self.client.get(
            f"/admin/academics/programoutcome/{other_outcome.pk}/change/"
        ).status_code, (302, 403, 404))
        response = self.client.post(
            f"/admin/academics/programoutcome/{other_outcome.pk}/change/",
            {"department": other.pk, "number": 2, "wording": "Changed"},
        )
        self.assertIn(response.status_code, (302, 403, 404))
        other_outcome.refresh_from_db()
        self.assertEqual(other_outcome.number, 1)
        self.assertEqual(other_outcome.wording, "Other department outcome")
        response = self.client.get("/admin/academics/programoutcome/")
        self.assertNotContains(response, "Other department outcome")
        self.assertNotContains(response, "Biomedical Engineering")

    def test_head_cannot_change_department_or_number_for_existing_outcome(self):
        outcome = ProgramOutcome.objects.create(
            department=self.department, number=1, wording="Official outcome"
        )
        response = self.client.post(
            f"/admin/academics/programoutcome/{outcome.pk}/change/",
            {"department": self.department.pk, "number": 2, "wording": "Changed"},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        outcome.refresh_from_db()
        self.assertEqual(outcome.number, 1)
        self.assertEqual(outcome.wording, "Changed")

    def test_head_cannot_delete_outcome(self):
        outcome = ProgramOutcome.objects.create(
            department=self.department, number=1, wording="Official outcome"
        )
        self.assertIn(
            self.client.get(f"/admin/academics/programoutcome/{outcome.pk}/delete/").status_code,
            (302, 403, 404),
        )
        self.assertTrue(ProgramOutcome.objects.filter(pk=outcome.pk).exists())

    def test_head_can_create_outcome_only_for_owned_department(self):
        response = self.client.post("/admin/academics/programoutcome/add/", {
            "department": self.department.pk, "number": 1, "wording": "Outcome one",
            "_save": "Save",
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(ProgramOutcome.objects.filter(department=self.department).exists())

    def test_head_cannot_create_outcome_for_another_department(self):
        other = Department.objects.create(code="BIO", name="Biomedical Engineering")
        response = self.client.post("/admin/academics/programoutcome/add/", {
            "department": other.pk, "number": 1, "wording": "Outcome one",
            "_save": "Save",
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(ProgramOutcome.objects.filter(department=other).exists())

    def test_head_cannot_reassign_department_head(self):
        response = self.client.post(f"/admin/academics/department/{self.department.pk}/change/", {
            "code": "CSE", "name": "Computer Engineering", "head": "",
            "_save": "Save",
        })
        self.assertIn(response.status_code, (200, 302))
        self.department.refresh_from_db()
        self.assertEqual(self.department.head_id, self.user.pk)
