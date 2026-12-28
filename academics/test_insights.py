from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from outcomes.services import student_scores

from .insights import CourseGraph
from .models import CourseOffering, Department, StudentProfile


class InsightsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", stdout=StringIO())
        cls.course = CourseOffering.objects.select_related("course__department").get(course__code="CSE311")
        cls.user = cls.course.instructor.user

    def setUp(self):
        self.client.force_login(self.user)

    def test_dashboard_alerts_use_the_same_scoped_diagnostics(self):
        url = reverse("instructor-dashboard")
        page = self.client.get(url, {"alerts":self.course.pk})
        self.assertEqual(page.context["coverage"], CourseGraph(self.course).diagnostics()["coverage"])
        self.assertContains(page, "2 of 4 not entered")
        other = get_user_model().objects.get(username="demo_student")
        other.groups.add(self.user.groups.get(name="Instructor"))
        self.client.force_login(other)
        self.assertEqual(self.client.get(url, {"alerts":self.course.pk}).status_code, 404)

    def test_edges_coverage_and_missing_inputs(self):
        graph = CourseGraph(self.course)
        info = graph.diagnostics()
        self.assertEqual(len(graph.edges), 7)
        self.assertEqual([(c.mapped, c.total) for c in info["coverage"]],
                         [(2, 2), (2, 2), (2, 2), (2, 11), (2, 4)])
        self.assertEqual(info["invalid"], 0)
        self.course.assessments.create(title="Open", weight=3)
        info = CourseGraph(self.course).diagnostics()
        self.assertEqual(info["coverage"][0].remaining, 1)
        self.assertEqual(info["invalid"], 0)
        self.assertEqual(info["weight_total"], 103)

    def test_empty_coverages_are_not_perfect(self):
        course = self.course.course.department.courses.create(code="EMPTY", title="Empty")
        offering = course.offerings.create(term=self.course.term, instructor=self.course.instructor)
        coverage = CourseGraph(offering).diagnostics()["coverage"]
        self.assertIsNone(coverage[0].percent)
        self.assertIsNone(coverage[-1].percent)

    def test_comparison_uses_official_results_and_excludes_unrelated_offerings(self):
        data = CourseGraph(self.course).compare()
        student, cells = data["students"][0]
        lo, po = student_scores(student)
        self.assertEqual(cells[2][0], lo[0].score)
        self.assertEqual(cells[4][0], po[0].score)
        self.assertIsNone(data["students"][1][1][6][0])  # PO3 belongs to CSE321.
        self.assertNotIn("Quiz", data["columns"])

    def test_role_and_offering_boundary(self):
        other = get_user_model().objects.get(username="demo_student")
        self.client.force_login(other)
        for name in ("course-insights", "course-comparison"):
            url = reverse(name, args=[self.course.pk])
            self.assertEqual(self.client.get(url).status_code, 403)
        other.groups.add(self.user.groups.get(name="Instructor"))
        for name in ("course-insights", "course-comparison"):
            self.assertEqual(self.client.get(reverse(name, args=[self.course.pk])).status_code, 404)

    def test_dashboard_and_compare_queries_are_bounded(self):
        def measure(name):
            with CaptureQueriesContext(connection) as queries:
                response = self.client.get(reverse(name, args=[self.course.pk]))
                self.assertEqual(response.status_code, 200)
            return len(queries)
        names = ["course-insights", "course-comparison"]
        original = [measure(n) for n in names]
        for i in range(5):
            user = get_user_model().objects.create(username=f"learner{i}")
            profile = StudentProfile.objects.create(
                user=user, department=self.course.course.department, student_number=f"TEST{i}"
            )
            self.course.enrollments.create(student=profile)
            self.course.learning_outcomes.create(number=10+i, description="New")
        self.assertEqual([measure(n) for n in names], original)
        self.assertLessEqual(max(original), 14)

    def test_course_comparisons_scope_counts_and_filters(self):
        dept = Department.objects.get(code="CSE")
        url = reverse("department-report", args=[dept.pk])
        self.assertEqual(self.client.get(url, {"compare":1}).status_code, 404)
        self.client.force_login(dept.head)
        page = self.client.get(url, {"compare":1, "target":80})
        self.assertEqual(len(page.context["course_rows"]), 3)
        self.assertEqual(page.context["course_rows"][0].average, page.context["rows"][0].average)
        self.assertNotContains(page, "DEMO001")
