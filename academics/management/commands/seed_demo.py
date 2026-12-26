from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction

from academics.models import AcademicTerm, Department, InstructorProfile, StudentProfile


def record(manager, defaults=None, **lookup):
    """Reuse matching fixture rows and stop rather than overwrite edited data."""
    values = defaults or {}
    try:
        row, created = manager.get_or_create(defaults=values, **lookup)
    except IntegrityError as exc:
        raise CommandError(f"Cannot create {manager.model._meta.verbose_name} in the demo dataset.") from exc
    if not created and any(getattr(row, field) != value for field, value in values.items()):
        raise CommandError(f"Conflicting {manager.model._meta.verbose_name} in the demo dataset.")
    return row


def demo_user(username, role=None, staff=False):
    email = f"{username}@example.test"
    user, created = get_user_model().objects.get_or_create(
        username=username,
        defaults={"email": email, "is_staff": staff, "password": make_password(None)},
    )
    if (
        user.email != email or user.is_staff != staff or user.is_superuser
        or not user.is_active or user.user_permissions.exists()
    ):
        raise CommandError(f"Conflicting account {username}.")
    if created and role:
        user.groups.add(Group.objects.get_or_create(name=role)[0])
    if set(user.groups.values_list("name", flat=True)) != ({role} if role else set()):
        raise CommandError(f"Conflicting role for {username}.")
    return user


class Command(BaseCommand):
    help = "Load the synthetic StraitAI teaching dataset into a local demo database."

    @transaction.atomic
    def handle(self, *args, **options):
        head = demo_user("demo_head", staff=True)
        instructor = demo_user("demo_instructor", "Instructor")
        elif_user = demo_user("demo_elif", "Student")
        other_user = demo_user("demo_student", "Student")
        department = record(
            Department.objects, {"name": "Computer Engineering", "head": head}, code="CSE"
        )
        call_command("seed_outcomes", "CSE", stdout=self.stdout)
        teacher = record(InstructorProfile.objects, user=instructor)
        elif_profile = record(
            StudentProfile.objects, {"student_number": "DEMO001", "department": department}, user=elif_user
        )
        other = record(
            StudentProfile.objects, {"student_number": "DEMO002", "department": department}, user=other_user
        )
        term = record(
            AcademicTerm.objects,
            {"name": "Fall 2026", "start_date": date(2026, 9, 1), "end_date": date(2027, 1, 31)},
            code="DEMO-FALL-2026",
        )
        software = record(department.courses, {"title": "Software Engineering"}, code="CSE311")
        databases = record(department.courses, {"title": "Database Systems"}, code="CSE321")
        first = record(software.offerings, {"instructor": teacher}, term=term)
        second = record(databases.offerings, {"instructor": teacher}, term=term)
        elif_enrollment = record(first.enrollments, student=elif_profile)
        record(first.enrollments, student=other)
        other_enrollment = record(second.enrollments, student=other)

        midterm = record(first.assessments, {"weight": 40}, title="Midterm")
        project = record(first.assessments, {"weight": 60}, title="Project")
        quiz = record(second.assessments, {"weight": 100}, title="Quiz")
        lo1 = record(first.learning_outcomes, {"description": "Analyze software requirements"}, number=1)
        lo2 = record(first.learning_outcomes, {"description": "Design a software solution"}, number=2)
        lo3 = record(second.learning_outcomes, {"description": "Explain relational constraints"}, number=1)
        for assessment, outcome, weight in (
            (midterm, lo1, "0.6"), (project, lo1, "0.4"),
            (midterm, lo2, "0.4"), (project, lo2, "1"), (quiz, lo3, "1"),
        ):
            record(assessment.mappings, {"weight": Decimal(weight)}, learning_outcome=outcome)
        for outcome, number, weight in ((lo1, 1, 2), (lo2, 1, 1), (lo2, 2, 1), (lo3, 3, 3)):
            po = department.program_outcomes.get(number=number)
            record(outcome.program_mappings, {"weight": weight}, program_outcome=po)
        record(elif_enrollment.grades, {"score": 90}, assessment=midterm)
        record(elif_enrollment.grades, {"score": 80}, assessment=project)
        record(other_enrollment.grades, {"score": 72}, assessment=quiz)
        self.stdout.write("Demo ready. Set local passwords with changepassword for the accounts you need.")
