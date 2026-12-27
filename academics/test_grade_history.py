from concurrent.futures import ThreadPoolExecutor
from io import StringIO
from threading import Barrier

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import IntegrityError, connection, connections, transaction
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from .models import Assessment, Grade, GradeChange


class GradeHistoryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", stdout=StringIO())
        cls.exam = Assessment.objects.get(title="Midterm")
        cls.actor = cls.exam.offering.instructor.user
        cls.grade = cls.exam.grades.get()
        cls.args = [cls.exam.offering_id, cls.exam.pk, cls.grade.enrollment_id]

    def setUp(self):
        self.client.force_login(self.actor)

    def test_assessment_timeline_filters_other_students_and_stale_links(self):
        url = reverse("grade-activity", args=self.args[:2])
        page = self.client.get(url)
        self.assertEqual(len(page.context["events"]), 1)
        self.assertContains(page, "DEMO001")
        self.assertNotContains(page, "DEMO002")
        Grade.objects.filter(enrollment_id=self.args[-1]).delete()
        self.exam.offering.enrollments.get(pk=self.args[-1]).delete()
        self.assertEqual(len(self.client.get(url).context["events"]), 0)
        self.client.force_login(get_user_model().objects.get(username="demo_elif"))
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_manual_update_and_unchanged_save(self):
        url = reverse("grade-entry", args=self.args)
        before = GradeChange.objects.count()
        for old in ("90.00", "0.00"):
            response = self.client.post(url, {"score": "0", "original_score": old})
            self.assertEqual(response.status_code, 302)
        self.assertEqual(GradeChange.objects.count(), before+1)
        event = GradeChange.objects.first()
        self.assertEqual((event.previous, event.current, event.source, event.actor),
                         (90, 0, "manual", self.actor))
        self.assertContains(self.client.get(reverse("grade-history", args=self.args)), "0.00")
        self.exam.grades.update(score=3)
        self.assertEqual(GradeChange.objects.first().source, "database")

    def test_csv_creates_and_updates_only_on_confirmation(self):
        url = reverse("grade-import", args=self.args[:2])
        before = GradeChange.objects.count()
        upload = SimpleUploadedFile("demo.csv", b"student_number,score\nDEMO001,78\nDEMO002,0\n")
        preview = self.client.post(url, {"file": upload})
        self.assertEqual(GradeChange.objects.count(), before)
        response = self.client.post(url, {"token": preview.context["token"]})
        self.assertEqual(response.context["summary"], (1, 1, 0))
        self.assertCountEqual(
            GradeChange.objects.filter(actor=self.actor, source="csv").values_list(
                "operation", "previous", "current"
            ), [("create", None, 0), ("update", 90, 78)]
        )

    def test_failure_rolls_back_each_side(self):
        count = GradeChange.objects.count()
        with self.assertRaises(RuntimeError), transaction.atomic():
            self.exam.grades.update(score=22)
            self.assertEqual(GradeChange.objects.count(), count+1)
            raise RuntimeError("rollback")
        with self.assertRaises(IntegrityError), transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("SET LOCAL straitai.source = 'invalid'")
            self.exam.grades.update(score=10)
        self.assertEqual(self.exam.grades.get().score, 90)
        self.assertEqual(GradeChange.objects.count(), count)

    def test_delete_keeps_snapshot_and_history_is_read_only_and_scoped(self):
        self.exam.grades.all().delete()
        event = GradeChange.objects.first()
        self.assertEqual((event.operation, event.previous, event.current), ("delete", 90, None))
        url = reverse("grade-history", args=self.args)
        self.assertContains(self.client.get(url), "Delete")
        self.assertEqual(self.client.post(url).status_code, 405)
        self.client.force_login(get_user_model().objects.get(username="demo_head"))
        self.assertEqual(self.client.get(url).status_code, 403)
        student = get_user_model().objects.get(username="demo_elif")
        self.client.force_login(student)
        self.assertEqual(self.client.get(url).status_code, 403)
        student.groups.add(self.actor.groups.get(name="Instructor"))
        self.assertEqual(self.client.get(url).status_code, 404)


class ConcurrentHistoryTests(TransactionTestCase):
    def test_two_writers_form_one_contiguous_chain(self):
        call_command("seed_demo", stdout=StringIO())
        grade_id = Grade.objects.get(assessment__title="Midterm").pk
        start = Barrier(2, timeout=10)

        def write(score):
            try:
                with transaction.atomic():
                    start.wait()
                    Grade.objects.filter(pk=grade_id).update(score=score)
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(write, [62, 75]))
        first, last = GradeChange.objects.filter(grade_id=grade_id, operation="update").order_by("pk")
        self.assertEqual(first.previous, 90)
        self.assertEqual(last.previous, first.current)
        self.assertEqual(last.current, Grade.objects.get(pk=grade_id).score)
