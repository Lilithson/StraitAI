import csv
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, connection
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from academics.models import (
    AcademicTerm, AssessmentLOMapping, CourseOffering, Department, Enrollment, Grade,
    InstructorProfile, LOPOMapping, StudentProfile,
)
from .formats import FORMATS
from .services import MAX_BYTES, MAX_ROWS


class BulkImportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = get_user_model().objects.create_superuser(username="reviewer")
        cls.url = reverse("bulk-import")

    def setUp(self):
        self.client.force_login(self.admin)

    def post(self, kind, **values):
        return self.client.post(f"{self.url}?type={kind}", values)

    def preview(self, kind, lines=None):
        spec = FORMATS[kind]
        content = ",".join(spec.header) + "\n" + (spec.example if lines is None else lines)
        return self.post(kind, action="preview", file=SimpleUploadedFile(
            "file.csv", content.encode("utf-8-sig")
        ))

    def upload(self, kind, lines=None):
        preview = self.preview(kind, lines)
        self.assertIsNone(preview.context.get("error"), preview.context.get("rows"))
        result = self.post(kind, action="confirm", token=preview.context["token"])
        self.assertContains(result, "Import complete")
        return result

    def test_all_template_examples_preview_without_writes_then_create_once(self):
        for kind, spec in FORMATS.items():
            with self.subTest(kind=kind):
                response = self.client.get(self.url, {"type": kind, "template": "1"})
                self.assertEqual(response.content.decode("utf-8-sig").strip().replace('"', ''), ",".join(spec.header))
                with CaptureQueriesContext(connection) as queries:
                    preview = self.preview(kind)
                self.assertFalse(any(q["sql"].startswith(("INSERT", "UPDATE", "DELETE")) for q in queries))
                self.assertNotIn("error", preview.context)
                token = preview.context["token"]
                result = self.post(kind, action="confirm", token=token)
                self.assertEqual(result.context["summary"], 1)
                self.assertNotIn("summary", self.post(kind, action="confirm", token=token).context)
                self.assertNotIn("token", self.preview(kind).context)
        self.assertEqual(Enrollment.objects.count(), 1)
        self.assertEqual(AssessmentLOMapping.objects.count(), 1)
        self.assertEqual(LOPOMapping.objects.count(), 1)
        self.assertFalse(Grade.objects.exists())
        self.assertTrue(InstructorProfile.eligible().exists())
        self.assertTrue(StudentProfile.objects.get().user.groups.filter(name="Student").exists())
        self.assertEqual(Department.objects.get().head.username, "head01")
        for user in get_user_model().objects.exclude(pk=self.admin.pk):
            self.assertFalse(user.has_usable_password() or user.is_staff or user.is_superuser)

    def test_authentication_scope_csrf_and_no_cache(self):
        self.assertIn("no-store", self.client.get(self.url)["Cache-Control"])
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)
        staff = get_user_model().objects.create_user("head", is_staff=True)
        Department.objects.create(code="CSE", name="Engineering", head=staff)
        self.client.force_login(staff)
        for method in (self.client.get, self.client.post):
            for data in ({"template": 1}, {"action": "confirm"}, {"action": "preview"}, {"action": "errors"}):
                self.assertEqual(method(self.url, data).status_code, 403)
        self.assertNotContains(self.client.get(reverse("admin:index")), self.url)
        guarded = Client(enforce_csrf_checks=True)
        guarded.force_login(self.admin)
        self.assertEqual(guarded.post(self.url, {"action": "preview"}).status_code, 403)
        self.assertContains(guarded.get(reverse("admin:index")), self.url)

    def test_signed_preview_cannot_change_actor_type_or_purpose(self):
        token = self.preview("departments").context["token"]
        for kind, action, value in (("terms", "confirm", token), ("departments", "errors", token),
                                    ("departments", "confirm", token + "x")):
            self.assertEqual(self.post(kind, action=action, token=value).status_code, 400)
        with patch("django.core.signing.time.time", return_value=10**10):
            self.assertEqual(self.post("departments", action="confirm", token=token).status_code, 400)
        self.client.force_login(get_user_model().objects.create_superuser("second"))
        self.assertEqual(self.post("departments", action="confirm", token=token).status_code, 400)
        self.assertFalse(Department.objects.exists())

    def test_limits_and_malformed_input(self):
        for name, content in [
            ("x.csv", b"code,name\n"), ("x.txt", b"code,name\nA,B"),
            ("x.csv", b"code,name\nA,\xff"), ("x.csv", b"code,name\nA,\0"),
            ("x.csv", b'code,name\nA,"unclosed'), ("x.csv", b"code,name\nA"),
            ("x.csv", b"code,name\nA,B,C"), ("x.csv", b"code,name\nA,B\n" + b"a" * MAX_BYTES),
            ("x.csv", b"code,name\n" + b"A,B\n" * (MAX_ROWS + 1)),
        ]:
            result = self.post("departments", action="preview", file=SimpleUploadedFile(name, content))
            self.assertContains(result, "Import rejected")
            self.assertNotIn("token", result.context)
        self.assertEqual(self.client.get(self.url, {"type": "grades"}).status_code, 400)
        self.assertFalse(Department.objects.exists())

    def test_duplicate_warning_error_download_and_escaping(self):
        page = self.preview("departments", " CSE ,Computing\nCSE,Other\nMBG,")
        self.assertContains(page, "Outer whitespace trimmed")
        self.assertContains(page, "Duplicate code from row 2")
        self.assertNotIn("token", page.context)
        result = self.post("departments", action="errors", token=page.context["error_token"])
        rows = list(csv.reader(StringIO(result.content.decode("utf-8-sig"))))
        self.assertEqual([r[0] for r in rows[1:]], ["3", "4"])
        self.assertNotIn("Computing", result.content.decode())
        with patch("academic_import.views.Batch.validate") as validate:
            from .services import Row
            validate.return_value = [Row(2, [], " =1+2")]
            token = self.preview("departments").context["error_token"]
        result = self.post("departments", action="errors", token=token)
        self.assertIn("' =1+2", result.content.decode())

    def test_fatal_persistence_error_rolls_back_entire_batch(self):
        token = self.preview("departments", "A,First\nB,Second").context["token"]
        save = Department.save

        def fail_late(obj, **kwargs):
            if obj.code == "B":
                raise IntegrityError("simulated race")
            save(obj, **kwargs)

        with patch.object(Department, "save", fail_late):
            self.assertEqual(self.post("departments", action="confirm", token=token).status_code, 409)
        self.assertFalse(Department.objects.exists())

    def test_account_and_group_rollback(self):
        token = self.preview("instructors").context["token"]
        with patch.object(InstructorProfile, "save", side_effect=IntegrityError):
            self.assertEqual(self.post("instructors", action="confirm", token=token).status_code, 409)
        self.assertFalse(get_user_model().objects.filter(username="teacher01").exists())
        self.assertFalse(InstructorProfile.objects.exists())

    def test_conflict_between_steps_and_head_protection(self):
        token = self.preview("departments", "CSE,One\nBME,Two").context["token"]
        dept = Department.objects.create(code="CSE", name="Existing")
        self.assertContains(self.post("departments", action="confirm", token=token), "changed")
        self.assertFalse(Department.objects.filter(code="BME").exists())
        token = self.preview("heads").context["token"]
        dept.head = self.admin
        dept.save()
        self.assertContains(self.post("heads", action="confirm", token=token), "changed")
        self.assertFalse(get_user_model().objects.filter(username="head01").exists())
        dept.refresh_from_db()
        self.assertEqual(dept.head, self.admin)

    def test_dependency_identity_is_checked_again(self):
        self.upload("departments")
        token = self.preview("courses").context["token"]
        Department.objects.update(code="OTHER")
        self.upload("departments")
        self.assertContains(self.post("courses", action="confirm", token=token), "changed")
        self.assertFalse(Department.objects.get(code="CSE").courses.exists())

    def test_invalid_dates_references_weights_and_canonical_duplicates(self):
        for kind in ("departments", "terms", "instructors", "courses", "offerings", "program", "learning", "assessments"):
            self.upload(kind)
        for kind, lines in [
            ("terms", "A,Date,2025-02-30,2025-04-01"), ("terms", "A,Date,2025-03-01,2025-02-01"),
            ("students", "CSE,S1,new1,,\nCSE,S1,new2,,"), ("instructors", "teacher01,,"),
            ("program", "CSE,12,Out of range"), ("learning", "CSE,CSE311,2025F,02,A\nCSE,CSE311,2025F,2,B"),
            ("courses", "BAD,XYZ,Wrong"), ("offerings", "CSE,CSE311,2025F,missing"),
            ("assessments", "CSE,CSE311,2025F,Quiz,0"), ("assessments", "CSE,CSE311,2025F,Quiz,100.1"),
            ("assessment_lo", "CSE,CSE311,2025F,Midterm,2,1"), ("assessment_lo", "CSE,CSE311,2025F,Midterm,1,0.00001"),
            ("lo_po", "CSE,CSE311,2025F,1,1,6"), ("lo_po", "CSE,CSE311,2025F,1,1,2.5"),
        ]:
            with self.subTest(kind=kind, lines=lines):
                page = self.preview(kind, lines)
                self.assertContains(page, "Import rejected")
                self.assertNotIn("token", page.context)
        self.assertEqual(AcademicTerm.objects.count(), 1)

    def test_reject_privilege_columns_and_existing_users(self):
        for column in ("is_staff", "is_superuser", "password", "groups"):
            upload = SimpleUploadedFile("users.csv", f"username,first_name,last_name,{column}\nnew,A,B,1".encode())
            self.assertContains(self.post("instructors", action="preview", file=upload), "template header")
        self.assertNotIn("token", self.preview("instructors", "reviewer,,").context)
        self.assertFalse(self.admin.groups.exists())

    def test_eligibility_and_department_boundaries(self):
        self.upload("departments", "CSE,Computing\nBME,Engineering")
        for kind in ("terms", "instructors", "courses"):
            self.upload(kind)
        token = self.preview("offerings").context["token"]
        instructor = InstructorProfile.objects.get().user
        instructor.groups.clear()
        self.assertContains(self.post("offerings", action="confirm", token=token), "changed")
        self.assertFalse(CourseOffering.objects.exists())
        self.upload("instructors", "active,,")
        self.upload("offerings", "CSE,CSE311,2025F,active")
        self.upload("students", "BME,S001,new,,")
        self.assertContains(self.preview("enrollments"), "offering&#x27;s department")
        self.assertFalse(Enrollment.objects.exists())
