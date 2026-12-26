from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from academics.catalog import OFFICIAL_OUTCOMES
from academics.models import Department, ProgramOutcome


class Command(BaseCommand):
    help = "Load the official Computer Engineering outcomes into an existing department."

    def add_arguments(self, parser):
        parser.add_argument("department_code")

    @transaction.atomic
    def handle(self, *args, **options):
        code = options["department_code"]
        try:
            department = Department.objects.select_for_update().get(code=code)
        except Department.DoesNotExist as exc:
            raise CommandError(f"Unknown department {code!r}.") from exc
        if department.code != "CSE":
            raise CommandError("The official Computer Engineering catalog requires department code CSE.")

        created = 0
        for number, wording in enumerate(OFFICIAL_OUTCOMES, start=1):
            outcome, is_new = ProgramOutcome.objects.get_or_create(
                department=department, number=number, defaults={"wording": wording}
            )
            if outcome.wording != wording:
                raise CommandError(f"PO {number} differs from the official catalog. Review it before importing.")
            created += int(is_new)
        self.stdout.write(f"{code}: {created} outcomes created. All 11 are present.")
