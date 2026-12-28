import re
from decimal import Decimal
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .insights import CourseGraph
from .models import CourseOffering


class FlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", stdout=StringIO())
        cls.course = CourseOffering.objects.get(course__code="CSE311")

    def setUp(self):
        self.client.force_login(self.course.instructor.user)

    def test_visualization_preserves_every_mapping_and_its_weight(self):
        page = self.client.get(reverse("course-insights", args=[self.course.pk]))
        edges = CourseGraph(self.course).edges
        rows = re.findall(r'data-from="([^"]+)" data-to="([^"]+)" data-weight="([^"]+)"',
                          page.content.decode())
        self.assertCountEqual(
            [(start, end, Decimal(value)) for start, end, value in rows],
            [(start, end, weight) for start, end, _, _, weight in edges],
        )

    def test_empty_course_keeps_navigation_without_inventing_paths(self):
        course = self.course.course.department.courses.create(code="EMPTY", title="Empty")
        offering = course.offerings.create(term=self.course.term, instructor=self.course.instructor)
        page = self.client.get(reverse("course-insights", args=[offering.pk]))
        self.assertContains(page, "No mappings yet")
        self.assertNotContains(page, 'data-weight="')
        for route in ("assessments", "learning-outcomes", "program-mappings"):
            self.assertContains(page, reverse(route, args=[offering.pk]))
