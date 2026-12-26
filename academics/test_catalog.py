from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from .catalog import OFFICIAL_OUTCOMES
from .models import Department, ProgramOutcome


class OfficialOutcomeTests(TestCase):
    def setUp(self):
        self.department = Department.objects.create(code="CSE", name="Computer Engineering")

    def seed(self):
        call_command("seed_outcomes", "CSE", stdout=StringIO())

    def test_imports_all_eleven_in_order_without_duplicates(self):
        self.seed()
        self.seed()
        rows = ProgramOutcome.objects.filter(department=self.department).order_by("number")
        self.assertEqual(len(OFFICIAL_OUTCOMES), 11)
        self.assertEqual(
            list(rows.values_list("number", "wording")),
            list(enumerate(OFFICIAL_OUTCOMES, start=1)),
        )
        self.assertTrue(rows.get(number=1).wording.startswith("Gain adequate knowledge"))
        self.assertIn("legal consequences", rows.get(number=11).wording)

    def test_preserves_edited_wording_and_rolls_back_partial_import(self):
        ProgramOutcome.objects.create(
            department=self.department, number=5, wording="Department revision"
        )
        with self.assertRaises(CommandError):
            self.seed()
        self.assertEqual(
            list(ProgramOutcome.objects.values_list("number", "wording")),
            [(5, "Department revision")],
        )

    def test_unknown_department_is_rejected(self):
        with self.assertRaises(CommandError):
            call_command("seed_outcomes", "UNKNOWN", stdout=StringIO())
        self.assertFalse(ProgramOutcome.objects.exists())

    def test_cse_catalog_cannot_be_loaded_into_another_department(self):
        Department.objects.create(code="BIO", name="Biomedical Engineering")
        with self.assertRaises(CommandError):
            call_command("seed_outcomes", "BIO", stdout=StringIO())
        self.assertFalse(ProgramOutcome.objects.exists())
