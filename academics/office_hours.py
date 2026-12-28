"""Fixed slots and transactional office hours operations."""

from datetime import timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone

from .models import OFFICE_TIMES, InstructorProfile, Notification, Reservation, StudentProfile
from .views import workspace_name

Status = Reservation.Status
Kind = Notification.Kind
HORIZON = 30


def eligible_instructors(student):
    return (
        InstructorProfile.eligible()
        .filter(
            offerings__enrollments__student=student,
            offerings__course__department_id=student.department_id,
            user__is_superuser=False, user__headed_departments__isnull=True,
        )
        .exclude(user=student.user_id)
        .select_related("user").distinct().order_by("user__last_name", "user__username")
    )


def participant_reservations(user, role):
    reservations = Reservation.objects.select_related("instructor__user", "student__user")
    if role == "student":
        return reservations.filter(student__user=user)
    if role == "instructor":
        return reservations.filter(instructor__user=user)
    return reservations.none()


def fixed_slots(day, now):
    if day.weekday() >= 5 or not 0 <= (day - now.date()).days <= HORIZON:
        return []
    return [slot for slot in OFFICE_TIMES if day > now.date() or slot > now.time()]


def available_slots(student, instructor, day, now):
    busy = set(Reservation.objects.filter(
        Q(student=student) | Q(instructor=instructor),
        start_date=day, status__in=(Status.PENDING, Status.APPROVED),
    ).values_list("start_time", flat=True))
    return [slot for slot in fixed_slots(day, now) if slot not in busy]


@transaction.atomic
def request_slot(user, instructor, day, slot, topic):
    # Lock in the same order even when there is no reservation row to lock yet.
    student = get_object_or_404(
        StudentProfile.objects.select_for_update(of=("self",)),
        user=user, user__is_active=True, user__groups__name="Student",
    )
    instructor = get_object_or_404(InstructorProfile.objects.select_for_update(), pk=instructor.pk)
    if not eligible_instructors(student).filter(pk=instructor.pk).exists():
        raise ValidationError("Choose an instructor from your enrolled courses.")
    if slot not in available_slots(student, instructor, day, timezone.localtime()):
        raise ValidationError("This time is no longer available. Choose another slot.")
    try:
        reservation = Reservation.objects.create(
            student=student, instructor=instructor, start_date=day, start_time=slot, topic=topic,
        )
    except IntegrityError as error:
        if getattr(getattr(error.__cause__, "diag", None), "constraint_name", None) in (
            "office_unique_active_student", "office_unique_active_instructor",
        ):
            raise ValidationError("This slot was just taken. Choose another time.") from error
        raise
    Notification.objects.create(
        recipient_id=instructor.user_id, reservation=reservation, kind=Kind.REQUEST,
    )
    return reservation


def is_future(reservation, now):
    return (reservation.start_date, reservation.start_time) > (now.date(), now.time())


@transaction.atomic
def change_status(user, role, pk, action):
    rows = participant_reservations(user, role).select_for_update(of=("self",))
    reservation = get_object_or_404(rows, pk=pk)
    instructor = role == "instructor"
    if action in ("approve", "reject") and not instructor:
        raise PermissionDenied
    pending = reservation.status == Status.PENDING
    if action == "cancel" and pending and instructor:
        raise PermissionDenied
    if not is_future(reservation, timezone.localtime()):
        raise ValidationError("This time has passed. The reservation is in your history.")
    if action == "approve" and pending:
        student = reservation.student
        if (
            not student.user.is_active or student.user.is_superuser
            or workspace_name(student.user) != "student-dashboard"
            or not eligible_instructors(student).filter(pk=reservation.instructor_id).exists()
        ):
            raise ValidationError("This student is no longer eligible. Reject this request.")
        reservation.status = Status.APPROVED
    elif action == "reject" and pending:
        reservation.status = Status.REJECTED
    elif action == "cancel" and (pending or reservation.status == Status.APPROVED):
        reservation.status = Status.CANCELLED
    else:
        raise ValidationError("This action is no longer available. Check the current status.")
    reservation.save(update_fields=["status"])
    recipient = reservation.student.user_id if instructor else reservation.instructor.user_id
    Notification.objects.create(recipient_id=recipient, reservation=reservation, kind=reservation.status)
    return reservation
