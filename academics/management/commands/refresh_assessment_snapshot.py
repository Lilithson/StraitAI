from django.core.management.base import BaseCommand
from django.db import connection

from reports.snapshot import refresh


class Command(BaseCommand):
    help = "Refresh the experimental PostgreSQL assessment snapshot. Live reports do not read it."

    def handle(self, **options):
        refresh()
        with connection.cursor() as cursor:
            cursor.execute("SELECT count(*), max(refreshed_at) FROM straitai_assessment_snapshot")
            count, stamp = cursor.fetchone()
        self.stdout.write(f"{count} assessments. Snapshot statement started at {stamp or 'unavailable (empty)'}.")
