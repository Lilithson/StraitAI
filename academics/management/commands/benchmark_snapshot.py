import json
import platform
from statistics import median
from time import perf_counter

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from academics.models import Department, Enrollment, Grade
from reports import snapshot
from reports.course import course_scores

from .benchmark_reports import make_cohort


def sample(call, repeats):
    measurements = []
    for _ in range(repeats):
        start = perf_counter()
        call()
        measurements.append(round((perf_counter() - start) * 1000, 4))
    return {"median_ms": round(median(measurements), 4), "samples_ms": measurements}


class Command(BaseCommand):
    help = "Compare equivalent PostgreSQL assessment aggregates on an empty disposable database."

    def add_arguments(self, parser):
        parser.add_argument("--students", type=int, default=500)
        parser.add_argument("--repeats", type=int, default=9)

    @transaction.atomic
    def handle(self, *args, **options):
        size, repeats = options["students"], options["repeats"]
        if (not connection.settings_dict["NAME"].startswith("p0_bench_")
                or get_user_model().objects.exists() or Department.objects.exists()
                or not 1 <= size <= 5000 or not 3 <= repeats <= 50):
            raise CommandError("Use a fresh p0_bench_ database, 1–5000 students and 3–50 repetitions.")
        department, offering = make_cohort(size)
        with connection.cursor() as cursor:
            cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
            cursor.execute("ANALYZE academics_grade, academics_enrollment, academics_studentprofile, "
                           "academics_assessment, academics_course, academics_courseoffering")
            cursor.execute("SHOW server_version")
            version = cursor.fetchone()[0]
        snapshot.refresh()
        with connection.cursor() as cursor:
            cursor.execute("ANALYZE straitai_assessment_snapshot")
        offerings = department.courses.values_list("offerings", flat=True)
        for course in type(offering).objects.select_related("course").filter(pk__in=offerings):
            expected = course_scores(course)["assessments"]
            live = snapshot.read(course.pk, materialized=False)
            cached = snapshot.read(course.pk, materialized=True)
            if live != cached:
                raise CommandError("Snapshot mismatch")
            snapshot.verify(live, expected)

        result = dict(students=size, enrollments=Enrollment.objects.count(), grades=Grade.objects.count(),
                      postgres=version, platform=platform.platform(), python=platform.python_version(),
                      repeats=repeats, verified_offerings=offerings.count())
        for name, cached in (("live", False), ("snapshot", True)):
            result[name] = sample(lambda: snapshot.read(offering.pk, materialized=cached), repeats)
        result["refresh"] = sample(snapshot.refresh, repeats)
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_total_relation_size('straitai_assessment_snapshot')")
            result["storage_bytes"] = cursor.fetchone()[0]
            for name, sql in (("live", snapshot.LIVE), ("snapshot", snapshot.SNAPSHOT)):
                cursor.execute("EXPLAIN (ANALYZE, BUFFERS) " + sql, [offering.pk])
                result[name]["plan"] = [row[0] for row in cursor.fetchall()]
                result[name]["queries"] = 1

        client = Client(HTTP_HOST="localhost")
        client.force_login(offering.instructor.user)
        url = reverse("course-report", args=[offering.pk]) + "?section=assessments"

        def request():
            if client.get(url).status_code != 200:
                raise CommandError("Course request failed")

        with CaptureQueriesContext(connection) as captured:
            request()
        # Later test-client requests clear Django's query log.
        query_count = len(captured)
        if not query_count:
            raise CommandError("Course request query count unavailable")
        result["live_request"] = sample(request, repeats)
        result["live_request"]["queries"] = query_count
        self.stdout.write(json.dumps(result, indent=2))
        transaction.set_rollback(True)
