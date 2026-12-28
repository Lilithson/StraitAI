import csv
from decimal import Decimal
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from reports.exports import cell

from .models import CourseOffering, Department


class ExportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", stdout=StringIO())
        cls.course = CourseOffering.objects.get(course__code="CSE311")
        cls.learner = get_user_model().objects.get(username="demo_elif")
        cls.head = Department.objects.get().head
        cls.urls = [
            reverse("student-report", args=[cls.learner.pk]),
            reverse("course-report", args=[cls.course.pk]),
            reverse("department-report", args=[cls.course.course.department_id]),
        ]

    def read(self, index, **filters):
        response = self.client.get(self.urls[index], {"export":"csv", **filters})
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response["Cache-Control"])
        self.assertIn(".csv", response["Content-Disposition"])
        return list(csv.DictReader(StringIO(response.content.decode("utf-8-sig"))))

    def test_cross_role_and_object_access(self):
        self.client.force_login(get_user_model().objects.get(username="demo_student"))
        for url, status in zip(self.urls, [404, 403, 404]):
            response = self.client.get(url, {"export":"csv"})
            self.assertEqual(response.status_code, status)
            self.assertNotIn("Content-Disposition", response)
        self.client.force_login(self.course.instructor.user)
        self.assertEqual(self.client.get(self.urls[1], {"section":"bad", "export":"csv"}).status_code, 400)

    def test_student_breakdown_and_missing_scores(self):
        self.client.force_login(self.learner)
        rows = self.read(0)
        self.assertEqual(Decimal(rows[0]["Score / 100"]), 90)
        self.assertEqual(Decimal(rows[2]["Weighted sum"]), 86)
        self.assertEqual(rows[-1]["Score / 100"], "")
        self.assertEqual(rows[-1]["Status"], "No data")
        self.assertFalse(any(r["Course"] == "CSE321" for r in rows))

    def test_course_scope_zero_and_untrusted_text(self):
        self.client.force_login(self.course.instructor.user)
        exam = self.course.assessments.get(title="Midterm")
        exam.title = '  =SUM(2,3)'
        exam.save()
        exam.grades.update(score=0)
        rows = self.read(1, section="assessments")
        self.assertEqual(len(rows), 2)
        # Title ordering depends on the database collation.
        by_item = {row["Item"]: row for row in rows}
        escaped_title = "'" + exam.title
        self.assertEqual(set(by_item), {escaped_title, "Project"})
        exam_row = by_item[escaped_title]
        self.assertEqual(Decimal(exam_row["Average / 100"]), 0)
        self.assertEqual(exam_row["Missing"], "1")
        self.assertNotIn("assessments", {row["Section"] for row in self.read(1, section="outcomes")})
        for prefix in ("=", "+", "-", "@", "\t", "\r", "\n", " \ufeff=", "＠"):
            self.assertTrue(cell(prefix+"text").startswith("'"))

    def test_department_optional_comparisons_and_target(self):
        self.client.force_login(self.head)
        rows = self.read(2, term=self.course.term_id, target="80")
        self.assertEqual(len(rows), 11)
        self.assertEqual(rows[2]["Target status"], "Below target")
        self.assertEqual(rows[3]["Target status"], "")
        self.assertEqual(len(self.read(2, compare=1)), 14)
