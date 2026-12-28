from django.core.management.base import BaseCommand
from django.utils import timezone

from academics.notifications import generate_reminders, reminder_candidates


class Command(BaseCommand):
    help = "Generate today's exam and approved office hours reminders for eligible participants."

    def handle(self, *args, **options):
        today = timezone.localdate()
        for user in reminder_candidates(today).iterator(chunk_size=500):
            generate_reminders(user, today=today)
        self.stdout.write(self.style.SUCCESS(f"Processed reminders for {today}."))
