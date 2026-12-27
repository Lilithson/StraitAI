from concurrent.futures import ThreadPoolExecutor
from io import StringIO
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import IntegrityError, connections
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse

from .models import CourseOffering, Grade, InstructorProfile


HEADER = b"student_number,score\n"


def upload(client, url, content, name="grades.csv"):
    return client.post(url, {"file": SimpleUploadedFile(name, content)})


class GradeImportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", stdout=StringIO())
        cls.offering = CourseOffering.objects.get(course__code="CSE311")
        cls.assessment = cls.offering.assessments.get(title="Midterm")
        cls.url = reverse("grade-import", args=[cls.offering.pk, cls.assessment.pk])
        cls.teacher = cls.offering.instructor.user

    def setUp(self):
        self.client.force_login(self.teacher)

    def scores(self):
        return dict(self.assessment.grades.values_list("enrollment__student__student_number", "score"))

    def preview(self, rows):
        page = upload(self.client, self.url, HEADER + rows)
        self.assertContains(page, "Confirm import")
        return page.context["token"]

    def test_template_preview_and_confirmation(self):
        roster = self.client.get(reverse("assessment-grades", args=[self.offering.pk, self.assessment.pk]))
        self.assertContains(roster, self.url)
        template = self.client.get(self.url, {"template": "1"})
        self.assertEqual(template.content, HEADER)
        self.assertEqual(template["Content-Type"], "text/csv; charset=utf-8")
        page = upload(self.client, self.url, b"\xef\xbb\xbf" + HEADER + b"DEMO001,88.25\r\nDEMO002,0\r\n")
        self.assertContains(page, "88.25")
        self.assertContains(page, "90.00")
        self.assertContains(page, "DEMO002")
        self.assertEqual(self.scores(), {"DEMO001": 90})
        result = self.client.post(self.url, {"token": page.context["token"]})
        self.assertContains(result, "1 created, 1 updated")
        self.assertEqual(self.scores(), {"DEMO001": 88.25, "DEMO002": 0})
        self.assertEqual(Grade.objects.count(), 4)

    def test_invalid_rows_block_the_entire_batch(self):
        for invalid in (b"DEMO002,101", b"DEMO002,-1", b"DEMO002,1.234", b"DEMO002,NaN",
                        b"DEMO002,", b"UNKNOWN,80", b"DEMO002,80,extra", b",80"):
            with self.subTest(row=invalid):
                page = upload(self.client, self.url, HEADER + b"DEMO001,55\n" + invalid)
                self.assertContains(page, "Row 3")
                self.assertNotContains(page, "Confirm import")
                self.assertEqual(self.scores(), {"DEMO001": 90})

    def test_duplicate_numbers_after_trimming_are_rejected(self):
        page = upload(self.client, self.url, HEADER + b"DEMO001,50\n DEMO001 ,60\n")
        self.assertContains(page, "Duplicate student number")
        self.assertNotContains(page, "Confirm import")
        self.assertEqual(self.scores(), {"DEMO001": 90})

    def test_file_validation(self):
        for content, name in (
            (b"", "grades.csv"), (HEADER, "grades.csv"), (b"score,student_number\n90,DEMO001", "grades.csv"),
            (HEADER + b"\xff", "grades.csv"), (HEADER + b'"DEMO001,80', "grades.csv"),
            (HEADER + b"DEMO\x00001,80", "grades.csv"),
            (HEADER + b"DEMO001,80", "grades.txt"), (HEADER + b"x" * 1048576, "grades.csv"),
        ):
            with self.subTest(name=name, length=len(content)):
                page = upload(self.client, self.url, content, name)
                self.assertContains(page, "Import rejected")
                self.assertNotContains(page, "Confirm import")

    def test_stale_grade_rejects_other_valid_rows_and_replay(self):
        token = self.preview(b"DEMO002,70\nDEMO001,60\n")
        self.assessment.grades.update(score=91)
        page = self.client.post(self.url, {"token": token})
        self.assertContains(page, "Row 3: Grade changed")
        self.assertEqual(self.scores(), {"DEMO001": 91})
        token = self.preview(b"DEMO002,70\n")
        self.client.post(self.url, {"token": token})
        self.assertContains(self.client.post(self.url, {"token": token}), "Grade changed")
        self.assertEqual(self.scores(), {"DEMO001": 91, "DEMO002": 70})

    def test_removed_enrollment_invalidates_the_batch(self):
        token = self.preview(b"DEMO001,55\nDEMO002,75\n")
        self.offering.enrollments.get(student__student_number="DEMO002").delete()
        page = self.client.post(self.url, {"token": token})
        self.assertContains(page, "Row 3: Enrollment changed")
        self.assertEqual(self.scores(), {"DEMO001": 90})

    def test_grade_entry_and_csv_confirmation_reject_each_others_stale_changes(self):
        enrollment = self.offering.enrollments.get(student__student_number="DEMO001")
        entry = reverse("grade-entry", args=[self.offering.pk, self.assessment.pk, enrollment.pk])
        roster = reverse("assessment-grades", args=[self.offering.pk, self.assessment.pk])
        token = self.preview(b"DEMO001,55\nDEMO002,70\n")
        self.assertRedirects(self.client.post(entry, {"original_score": 90, "score": 88}), roster)
        self.assertContains(self.client.post(self.url, {"token": token}), "Row 2: Grade changed")
        self.assertEqual(self.scores(), {"DEMO001": 88})

        original = self.client.get(entry).context["form"]["original_score"].value()
        token = self.preview(b"DEMO001,90\nDEMO002,70\n")
        self.assertContains(self.client.post(self.url, {"token": token}), "1 created, 1 updated")
        self.assertContains(self.client.post(entry, {"original_score": original, "score": 55}), "Grade changed")
        self.assertEqual(self.scores(), {"DEMO001": 90, "DEMO002": 70})

    def test_failed_update_rolls_back_the_preceding_insert(self):
        token = self.preview(b"DEMO002,75\nDEMO001,50\n")
        with patch.object(Grade.objects, "bulk_update", side_effect=IntegrityError):
            page = self.client.post(self.url, {"token": token})
        self.assertContains(page, "Import rejected")
        self.assertEqual(self.scores(), {"DEMO001": 90})

    def test_unchanged_scores_and_expired_previews(self):
        token = self.preview(b"DEMO001,90.00\n")
        result = self.client.post(self.url, {"token": token})
        self.assertContains(result, "0 created, 0 updated, 1 unchanged")
        with patch("django.core.signing.time.time", return_value=2000000000):
            result = self.client.post(self.url, {"token": token})
        self.assertContains(result, "Invalid or expired preview", status_code=400)
        self.assertEqual(self.scores(), {"DEMO001": 90})

    def test_row_limit_and_missing_file(self):
        page = upload(self.client, self.url, HEADER + b"DEMO001,50\n" * 5001)
        self.assertContains(page, "5,000 rows")
        self.assertNotContains(page, "Confirm import")
        self.assertContains(self.client.post(self.url), "Choose a CSV file.")

    def test_confirmation_is_bound_to_instructor_and_assessment(self):
        token = self.preview(b"DEMO001,55\n")
        project = self.offering.assessments.get(title="Project")
        other_url = reverse("grade-import", args=[self.offering.pk, project.pk])
        for url, value in ((other_url, token), (self.url, token + "x"), (self.url, "invalid")):
            self.assertContains(self.client.post(url, {"token": value}), "Invalid or expired preview", status_code=400)
        other = get_user_model().objects.create_user(username="other")
        other.groups.add(self.teacher.groups.get(name="Instructor"))
        self.client.force_login(other)
        self.assertEqual(self.client.post(self.url, {"token": token}).status_code, 404)
        self.offering.instructor = InstructorProfile.objects.create(user=other)
        self.offering.save()
        self.assertContains(self.client.post(self.url, {"token": token}), "Invalid or expired preview", status_code=400)
        self.assertEqual(self.scores(), {"DEMO001": 90})

    def test_only_assigned_instructors_can_upload_or_download(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)
        for username in ("demo_elif", "demo_head"):
            self.client.force_login(get_user_model().objects.get(username=username))
            self.assertEqual(self.client.get(self.url, {"template": "1"}).status_code, 403)
            self.assertEqual(upload(self.client, self.url, HEADER + b"DEMO001,55").status_code, 403)
        self.client.force_login(self.teacher)
        foreign = CourseOffering.objects.get(course__code="CSE321")
        url = reverse("grade-import", args=[self.offering.pk, foreign.assessments.get().pk])
        self.assertEqual(upload(self.client, url, HEADER + b"DEMO001,55").status_code, 404)


class ConcurrentImportTests(TransactionTestCase):
    def test_competing_confirmations_save_only_one_batch(self):
        call_command("seed_demo", stdout=StringIO())
        offering = CourseOffering.objects.get(course__code="CSE311")
        assessment = offering.assessments.get(title="Midterm")
        url = reverse("grade-import", args=[offering.pk, assessment.pk])
        teacher = offering.instructor.user
        barrier = Barrier(2, timeout=15)

        def submit(score):
            try:
                client = Client()
                client.force_login(teacher)
                page = upload(client, url, HEADER + f"DEMO001,{score}\nDEMO002,{score}\n".encode())
                token = page.context["token"]
                barrier.wait()
                return client.post(url, {"token": token}).content
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(submit, (71, 83)))
        self.assertEqual(sum(b"Import complete" in result for result in results), 1)
        self.assertEqual(sum(b"Grade changed" in result for result in results), 1)
        scores = list(assessment.grades.values_list("score", flat=True))
        self.assertEqual(len(scores), 2)
        self.assertEqual(scores[0], scores[1])
        self.assertIn(scores[0], (71, 83))
