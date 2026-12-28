"""Per-recipient reminders and inbox visibility, using the calendar's scope."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Exists, F, OuterRef, Q
from django.utils import timezone

from .calendar_views import calendar_scope
from .models import CalendarEvent, Notification, Reservation
from .office_hours import participant_reservations

Kind = Notification.Kind


def reminder_candidates(today):
    exams = CalendarEvent.objects.filter(
        offering__isnull=False, start_date__in=(today + timedelta(days=1), today + timedelta(days=7)),
    ).order_by()
    meetings = Reservation.objects.filter(
        start_date=today + timedelta(days=1), status=Reservation.Status.APPROVED,
    ).order_by()
    return get_user_model().objects.filter(is_active=True, is_superuser=False).filter(
        Q(pk__in=exams.values("offering__instructor__user"))
        | Q(pk__in=exams.values("offering__enrollments__student__user"))
        | Q(pk__in=meetings.values("instructor__user"))
        | Q(pk__in=meetings.values("student__user"))
    ).filter(groups__name__in=("Student", "Instructor")).distinct()


@transaction.atomic
def generate_reminders(user, scope=None, today=None):
    if not user.is_active:
        return False
    scope = scope or calendar_scope(user)
    if scope["role"] not in ("student", "instructor"):
        return False
    today = today or timezone.localdate()
    tomorrow = today + timedelta(days=1)
    week = today + timedelta(days=7)
    mine = Notification.objects.filter(recipient=user)
    # Skip previously delivered rows before locking. Unique keys arbitrate concurrent runs.
    sent = mine.filter(
        exam=OuterRef("pk"), exam_date=OuterRef("start_date"), exam_time=OuterRef("start_time"),
    ).filter(Q(exam_date=tomorrow, kind=Kind.EXAM_DAY) | Q(exam_date=week, kind=Kind.EXAM_WEEK))
    exams = scope["events"].filter(
        offering__isnull=False, start_date__in=[tomorrow, week],
    ).filter(~Exists(sent)).select_for_update(of=("self",)).order_by("pk")
    notices = [
        Notification(
            recipient=user, exam=exam, exam_date=exam.start_date, exam_time=exam.start_time,
            kind=Kind.EXAM_DAY if exam.start_date == tomorrow else Kind.EXAM_WEEK,
        )
        for exam in exams
    ]
    meetings = participant_reservations(user, scope["role"]).filter(
        start_date=tomorrow, status=Reservation.Status.APPROVED,
    ).filter(~Exists(mine.filter(reservation=OuterRef("pk"), kind=Kind.OFFICE_DAY)))
    notices.extend(
        Notification(recipient=user, reservation=row, kind=Kind.OFFICE_DAY)
        for row in meetings.select_for_update(of=("self",)).order_by("pk")
    )
    Notification.objects.bulk_create(notices, ignore_conflicts=True)
    return bool(notices)


def inbox(user, scope):
    meetings = participant_reservations(user, scope["role"])
    # Recheck access on every read. Rescheduled exams and cancelled meetings
    # must not leave stale reminders or private details in either inbox view.
    return Notification.objects.filter(recipient=user).filter(
        Q(reservation__in=meetings)
        | Q(exam__in=scope["events"], exam_date=F("exam__start_date"), exam_time=F("exam__start_time"),
            exam__offering__isnull=False)
    ).exclude(
        Q(kind=Kind.OFFICE_DAY) & ~Q(reservation__status=Reservation.Status.APPROVED)
    ).select_related("exam__offering__course", "reservation__student__user", "reservation__instructor__user")
