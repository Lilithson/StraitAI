from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import connection, transaction
from django.db.models import Count, Q
from django.utils import timezone

from .models import Attempt


class Refused(Exception):
    def __init__(self, reason, status=429):
        self.reason = reason
        self.status = status


def allowance(user):
    # Gemini daily quotas reset at midnight Pacific, including DST transitions.
    start = datetime.now(ZoneInfo("America/Los_Angeles")).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    counts = Attempt.objects.filter(created_at__gte=start).aggregate(
        total=Count("pk"), personal=Count("pk", filter=Q(owner=user))
    )
    remaining = max(0, settings.AI_DAILY_USER_LIMIT - counts["personal"])
    reason = ""
    if not remaining:
        reason = "You have used today's request allowance."
    elif counts["total"] >= settings.AI_GLOBAL_DAILY_LIMIT:
        reason = "The shared daily request limit has been reached."
    return {"remaining": remaining, "limit": settings.AI_DAILY_USER_LIMIT, "blocked": reason}


@transaction.atomic
def reserve(user, request_id):
    # A single short PostgreSQL transaction serializes global count + insert, even
    # for the first request of the day. Never hold this lock during network I/O.
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(1937011305, 1)")
    attempts = Attempt.objects.filter(owner=user)
    if attempts.filter(request_id=request_id).exists():
        raise Refused("Already submitted. Check your chat history.", 409)
    # A terminated worker cannot leave a user locked out indefinitely.
    cutoff = timezone.now() - timedelta(minutes=2)
    if attempts.filter(pending=True, created_at__gte=cutoff).exists():
        raise Refused("A request is still in progress. Please wait.", 409)
    reason = allowance(user)["blocked"]
    if reason:
        raise Refused(reason)
    return Attempt.objects.create(owner=user, request_id=request_id)
