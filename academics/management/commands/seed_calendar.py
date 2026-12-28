from datetime import date, time

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from academics.management.commands.seed_demo import record
from academics.models import AcademicTerm, CalendarEvent, CourseOffering, Department


class Command(BaseCommand):
    help = "Add sample academic dates and exams to the Fall 2026 demo created by seed_demo."

    @transaction.atomic
    def handle(self, *args, **options):
        try:
            term = AcademicTerm.objects.get(code="DEMO-FALL-2026")
            department = Department.objects.get(code="CSE")
            courses = {
                code: CourseOffering.objects.get(term=term, course__department=department, course__code=code)
                for code in ("CSE311", "CSE321")
            }
        except (AcademicTerm.DoesNotExist, Department.DoesNotExist, CourseOffering.DoesNotExist) as exc:
            raise CommandError("Run seed_demo first to create the Fall 2026 offerings.") from exc

        for title, start, end in (
            ("Course registration", date(2026, 9, 1), date(2026, 9, 4)),
            ("Classes begin", date(2026, 9, 7), date(2026, 9, 7)),
            ("Add and drop deadline", date(2026, 9, 18), date(2026, 9, 18)),
            ("Midterm week", date(2026, 11, 9), date(2026, 11, 13)),
            ("Winter break", date(2026, 12, 28), date(2027, 1, 3)),
            ("Final exam period", date(2027, 1, 11), date(2027, 1, 22)),
            ("Grade submission deadline", date(2027, 1, 27), date(2027, 1, 27)),
        ):
            record(CalendarEvent.objects, {"end_date": end}, department=department, term=term,
                   title=title, start_date=start, offering=None).full_clean()

        for code, title, day, start, end, room in (
            ("CSE311", "Midterm", date(2026, 11, 10), time(10), time(11, 30), "Room A201"),
            ("CSE321", "Quiz", date(2026, 12, 17), time(14), time(15), "Lab B104"),
            ("CSE311", "Final exam", date(2027, 1, 12), time(9), time(11), "Room A201"),
            ("CSE321", "Final exam", date(2027, 1, 15), time(13), time(15), "Lab B104"),
        ):
            record(
                CalendarEvent.objects,
                {"end_date": day, "start_time": start, "end_time": end, "location": room},
                department=department, term=term, title=title, start_date=day, offering=courses[code],
            ).full_clean()
        self.stdout.write("Fall 2026 calendar ready.")
