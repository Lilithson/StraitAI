from datetime import date
from statistics import median, quantiles
from time import perf_counter

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.test import Client
from django.urls import reverse

from academics.models import (
    AcademicTerm, Department, Enrollment, Grade, InstructorProfile, StudentProfile,
)


def make_cohort(size):
    users = get_user_model().objects
    head = users.create_user(username="benchmark_head")
    teacher = users.create_user(username="benchmark_teacher")
    teacher.groups.add(Group.objects.get_or_create(name="Instructor")[0])
    instructor = InstructorProfile.objects.create(user=teacher)
    department = Department.objects.create(code="BENCH", name="Synthetic department", head=head)
    term = AcademicTerm.objects.create(
        code="BENCH", name="Benchmark", start_date=date(2026, 9, 1), end_date=date(2027, 1, 31)
    )
    outcomes = [
        department.program_outcomes.create(number=n, wording=f"Outcome {n}") for n in range(1, 12)
    ]
    students = users.bulk_create([
        users.model(username=f"benchmark_{n}", password=make_password(None)) for n in range(size)
    ])
    group = Group.objects.get_or_create(name="Student")[0]
    group.user_set.add(*students)
    profiles = StudentProfile.objects.bulk_create([
        StudentProfile(user=user, department=department, student_number=f"BENCH{n}")
        for n, user in enumerate(students)
    ])
    for number in range(10):
        course = department.courses.create(code=f"BENCH{number}", title=f"Course {number}")
        offering = course.offerings.create(term=term, instructor=instructor)
        assessments = [
            offering.assessments.create(title=f"Assessment {n}", weight=1) for n in range(3)
        ]
        for n in range(2):
            outcome = offering.learning_outcomes.create(number=n + 1, description=f"LO {n + 1}")
            for assessment in assessments:
                assessment.mappings.create(learning_outcome=outcome, weight=1)
            outcome.program_mappings.create(program_outcome=outcomes[number + n], weight=n + 1)
        enrollments = Enrollment.objects.bulk_create([
            Enrollment(student=student, offering=offering) for student in profiles
        ])
        Grade.objects.bulk_create([
            Grade(enrollment=enrollment, assessment=assessment, score=(n + index + number) % 101)
            for n, enrollment in enumerate(enrollments)
            for index, assessment in enumerate(assessments)
            if (n + index + number) % 10
        ])
    return department, department.courses.get(code="BENCH0").offerings.get()


def plan_lines(node, depth=0):
    relation = node.get("Relation Name", "")
    index = node.get("Index Name", "")
    yield (
        f"{'  ' * depth}{node['Node Type']} {relation} {index} "
        f"rows={node['Actual Rows']} loops={node['Actual Loops']}"
    )
    for child in node.get("Plans", []):
        yield from plan_lines(child, depth + 1)


class Command(BaseCommand):
    help = "Measure report requests on a fresh disposable PostgreSQL database."

    def add_arguments(self, parser):
        parser.add_argument("--students", type=int, default=1000)

    def measure(self, name, user, url):
        client = Client(HTTP_HOST="localhost")
        client.force_login(user)
        queries = []

        def capture(execute, sql, params, many, context):
            queries.append((sql, params))
            return execute(sql, params, many, context)

        with connection.execute_wrapper(capture):
            response = client.get(url)
        if response.status_code != 200:
            raise CommandError(f"{name} returned HTTP {response.status_code}")
        timings = []
        for _ in range(20):
            start = perf_counter()
            response = client.get(url)
            timings.append((perf_counter() - start) * 1000)
            if response.status_code != 200:
                raise CommandError(f"{name} returned HTTP {response.status_code}")
        p95 = quantiles(timings, n=100, method="inclusive")[94]
        self.stdout.write(f"{name}: {len(queries)} queries, median={median(timings):.2f} ms, p95={p95:.2f} ms")
        with connection.cursor() as cursor:
            for sql, params in queries:
                if 'FROM "academics_enrollment"' not in sql and 'FROM "academics_grade"' not in sql:
                    continue
                cursor.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + sql, params)
                result = cursor.fetchone()[0][0]
                root = result["Plan"]
                self.stdout.write(
                    f"{result['Execution Time']:.3f} ms, shared hits={root['Shared Hit Blocks']}, "
                    f"reads={root['Shared Read Blocks']}"
                )
                self.stdout.write("\n".join(plan_lines(root)))

    @transaction.atomic
    def handle(self, *args, **options):
        size = options["students"]
        if size < 1 or get_user_model().objects.exists() or Department.objects.exists():
            raise CommandError("Use a fresh disposable database and a positive student count.")
        department, offering = make_cohort(size)
        with connection.cursor() as cursor:
            cursor.execute("ANALYZE academics_enrollment, academics_grade, academics_studentprofile")
            cursor.execute("SHOW transaction_isolation")
            self.stdout.write(f"PostgreSQL {connection.pg_version}, isolation={cursor.fetchone()[0]}")
        self.stdout.write(f"Students={size}, enrollments={Enrollment.objects.count()}, grades={Grade.objects.count()}")
        self.measure("Course", offering.instructor.user, reverse("course-report", args=[offering.pk]))
        self.measure("Department", department.head, reverse("department-report", args=[department.pk]))
        transaction.set_rollback(True)
