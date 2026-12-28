from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from reports import snapshot
from reports.course import course_scores

from .models import CourseOffering


class SnapshotTests(TestCase):
    def test_refresh_equivalence_and_staleness(self):
        call_command("seed_demo", stdout=StringIO())
        course = CourseOffering.objects.get(course__code="CSE311")
        course.assessments.create(title="Not graded", weight=2)
        snapshot.refresh()
        before = snapshot.read(course.pk, materialized=True)
        snapshot.verify(before, course_scores(course)["assessments"])
        course.assessments.get(title="Midterm").grades.update(score=0)
        self.assertEqual(snapshot.read(course.pk, materialized=True), before)
        live = snapshot.read(course.pk, materialized=False)
        self.assertNotEqual(live, before)
        snapshot.verify(live, course_scores(course)["assessments"])
        call_command("refresh_assessment_snapshot", stdout=StringIO())
        self.assertEqual(snapshot.read(course.pk, materialized=True), live)
