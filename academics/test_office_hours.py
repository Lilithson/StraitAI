from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timedelta
from io import StringIO
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, connections, transaction
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from .models import (
    AcademicTerm, CalendarEvent, Course, CourseOffering, Department, Enrollment, InstructorProfile,
    Notification, Reservation, StudentProfile,
)
from .notifications import generate_reminders
from .office_hours import available_slots, change_status, fixed_slots, request_slot

Kind = Notification.Kind
Status = Reservation.Status


class OfficeFixture:
    def setUp(self):
        super().setUp()
        self.now = timezone.make_aware(datetime(2027, 3, 1, 9, 15))  # Monday in the application timezone
        self.clock = self.enterContext(patch("django.utils.timezone.now", return_value=self.now))
        self.day = self.now.date() + timedelta(days=1)
        self.head = get_user_model().objects.create_user("head")
        self.department = Department.objects.create(code="ENG", name="Engineering", head=self.head)
        self.term = AcademicTerm.objects.create(
            code="SPR", name="Spring", start_date=self.now.date(), end_date=self.day + timedelta(days=80),
        )
        self.teacher, self.other_teacher = [self.instructor(name) for name in ("Ada", "Grace")]
        self.student, self.peer = [self.pupil(name) for name in ("Sam", "Jo")]
        self.course = self.offering("A", self.teacher)
        self.other_course = self.offering("B", self.other_teacher)
        Enrollment.objects.create(student=self.student, offering=self.course)
        Enrollment.objects.create(student=self.student, offering=self.other_course)
        Enrollment.objects.create(student=self.peer, offering=self.other_course)

    def instructor(self, name):
        user = get_user_model().objects.create_user(name)
        user.groups.add(Group.objects.get_or_create(name="Instructor")[0])
        return InstructorProfile.objects.create(user=user)

    def pupil(self, name):
        user = get_user_model().objects.create_user(name)
        user.groups.add(Group.objects.get_or_create(name="Student")[0])
        return StudentProfile.objects.create(user=user, student_number=f"ID-{name}", department=self.department)

    def offering(self, code, teacher):
        course = Course.objects.create(code=code, title=code, department=self.department)
        return CourseOffering.objects.create(course=course, term=self.term, instructor=teacher)

    def book(self, **changes):
        self.client.force_login(self.student.user)
        data = {"instructor": self.teacher.pk, "day": self.day.isoformat(), "slot": "10:30",
                "topic": "Private topic"}
        return self.client.post(reverse("office-book"), {**data, **changes})

    def decide(self, user, action, row):
        self.client.force_login(user)
        return self.client.post(reverse("office-decide", args=[row.pk, action]))

    def calendar(self, user):
        self.client.force_login(user)
        return self.client.get(reverse("calendar"), {"month": self.day, "day": self.day})


class ReservationTests(OfficeFixture, TestCase):
    def test_schedule_and_boundary_times(self):
        slots = fixed_slots(self.day, self.now)
        self.assertEqual(slots, [time(h, m) for h in (9, 10, 11, 13, 14, 15) for m in (0, 30)])
        self.assertEqual(fixed_slots(self.now.date(), self.now), slots[1:])
        self.assertEqual(fixed_slots(self.now.date(), self.now.replace(minute=30)), slots[2:])
        for offset in (-3, 5, 6, 31):
            self.assertEqual(fixed_slots(self.now.date() + timedelta(days=offset), self.now), [])
        self.assertEqual(fixed_slots(self.now.date() + timedelta(days=30), self.now), slots)

    def test_server_checks_forged_slots_topic_and_eligibility(self):
        for slot in ("09:15", "12:00", "12:30", "16:00", "09:00:01"):
            self.assertEqual(self.book(slot=slot).status_code, 200)
        for offset in (-3, 0, 5, 6, 31):
            self.book(day=(self.now.date() + timedelta(days=offset)).isoformat(), slot="09:00")
        self.book(topic="x" * 161)
        self.book(instructor=self.instructor("Unassigned").pk)
        self.teacher.user.is_active = False
        self.teacher.user.save()
        self.book()
        self.assertFalse(Reservation.objects.exists())
        self.assertFalse(Notification.objects.exists())
        self.assertEqual(self.book(instructor=self.other_teacher.pk, topic="").status_code, 302)

    def test_pending_then_approved_in_both_calendars_and_cancelled(self):
        self.assertEqual(self.book().status_code, 302)
        row = Reservation.objects.get()
        self.assertEqual(row.status, Status.PENDING)
        self.assertEqual(row.end_time, time(11))
        self.assertEqual(Notification.objects.get().recipient, self.teacher.user)
        for user in (self.teacher.user, self.student.user):
            self.assertNotContains(self.calendar(user), "Private topic")
            self.assertContains(self.client.get(reverse("office-hours")), "Private topic")
        self.assertEqual(self.decide(self.teacher.user, "approve", row).status_code, 302)
        self.assertTrue(Notification.objects.filter(kind=Kind.APPROVED, recipient=self.student.user).exists())
        for user, other in ((self.teacher.user, "Sam"), (self.student.user, "Ada")):
            page = self.calendar(user)
            self.assertContains(page, "Private topic")
            self.assertContains(page, "calendar-band color-office")
            self.assertContains(page, f"Office Hours · {other}")
            self.assertContains(page, "10:30–11:00")
        self.assertFalse(CalendarEvent.objects.exists())
        self.decide(self.student.user, "cancel", row)
        self.assertTrue(Notification.objects.filter(kind=Kind.CANCELLED, recipient=self.teacher.user).exists())
        for user in (self.teacher.user, self.student.user):
            self.assertNotContains(self.calendar(user), "Private topic")
            self.assertContains(self.client.get(reverse("office-hours")), "Cancelled")
        self.assertEqual(self.book().status_code, 302)

    def test_reject_release_and_prevent_repeated_decisions(self):
        self.book()
        row = Reservation.objects.get()
        self.decide(self.teacher.user, "reject", row)
        self.decide(self.teacher.user, "approve", row)
        self.decide(self.student.user, "cancel", row)
        row.refresh_from_db()
        self.assertEqual(row.status, Status.REJECTED)
        self.assertEqual(Notification.objects.get(recipient=self.student.user).kind, Kind.REJECTED)
        self.assertNotContains(self.calendar(self.teacher.user), "Private topic")
        self.assertEqual(self.book().status_code, 302)
        self.decide(self.student.user, "cancel", Reservation.objects.latest("pk"))
        self.assertEqual(self.book().status_code, 302)

    def test_instructor_can_only_cancel_approved(self):
        self.book()
        row = Reservation.objects.get()
        self.assertEqual(self.decide(self.teacher.user, "cancel", row).status_code, 403)
        self.decide(self.teacher.user, "approve", row)
        self.decide(self.teacher.user, "cancel", row)
        self.assertTrue(Notification.objects.filter(recipient=self.student.user, kind=Kind.CANCELLED).exists())
        self.assertEqual(self.book().status_code, 302)

    def test_expired_requests_are_history_and_past_meetings_are_locked(self):
        self.book()
        self.book(slot="11:00")
        first, second = Reservation.objects.all()
        self.decide(self.teacher.user, "approve", first)
        self.clock.return_value = self.now + timedelta(days=2)
        self.decide(self.teacher.user, "cancel", first)
        self.decide(self.teacher.user, "approve", second)
        page = self.client.get(reverse("office-hours"))
        self.assertContains(page, "Expired")
        self.assertNotContains(page, "Confirm cancellation")
        self.assertEqual(list(Reservation.objects.values_list("status", flat=True)),
                         [Status.APPROVED, Status.PENDING])

    def test_enrollment_rechecked_at_approval(self):
        self.book()
        Enrollment.objects.filter(offering=self.course).delete()
        self.decide(self.teacher.user, "approve", Reservation.objects.get())
        self.assertEqual(Reservation.objects.get().status, Status.PENDING)

    def test_revoked_student_role_blocks_approval(self):
        self.book()
        self.student.user.groups.clear()
        self.decide(self.teacher.user, "approve", Reservation.objects.get())
        self.assertEqual(Reservation.objects.get().status, Status.PENDING)

    def test_role_ownership_and_post_csrf(self):
        self.assertEqual(self.client.get(reverse("office-hours")).status_code, 302)
        self.book()
        row = Reservation.objects.get()
        self.assertEqual(self.decide(self.student.user, "approve", row).status_code, 403)
        for user in (self.peer.user, self.other_teacher.user, self.head):
            self.assertNotContains(self.calendar(user), "Private topic")
            self.assertIn(self.decide(user, "cancel", row).status_code, (403, 404))
        self.assertEqual(self.decide(self.other_teacher.user, "approve", row).status_code, 404)
        self.assertEqual(self.client.get(reverse("office-book")).status_code, 403)
        self.decide(self.teacher.user, "approve", row)
        for user in (self.peer.user, self.other_teacher.user, self.head):
            self.assertNotContains(self.calendar(user), "Private topic")
        url = reverse("office-decide", args=[row.pk, "cancel"])
        secure = Client(enforce_csrf_checks=True)
        secure.force_login(self.student.user)
        self.assertEqual(secure.get(url).status_code, 405)
        for path in (url, reverse("office-book"), reverse("notification-preview"),
                     reverse("notifications-read-all")):
            self.assertEqual(secure.post(path).status_code, 403)

    def test_student_and_instructor_conflicts_at_both_layers(self):
        self.book()
        row = Reservation.objects.get()
        for status in (Status.PENDING, Status.APPROVED):
            if status == Status.APPROVED:
                self.decide(self.teacher.user, "approve", row)
            for pupil, teacher in ((self.student, self.other_teacher), (self.peer, self.teacher)):
                self.assertNotIn(row.start_time, available_slots(pupil, teacher, self.day, self.now))
                with self.assertRaises(IntegrityError), transaction.atomic():
                    Reservation.objects.create(student=pupil, instructor=teacher, start_date=self.day,
                                               start_time=row.start_time)
        for day, slot in ((self.day, time(9, 15)), (self.day + timedelta(days=4), time(9))):
            with self.assertRaises(IntegrityError), transaction.atomic():
                Reservation.objects.create(student=self.peer, instructor=self.teacher,
                                           start_date=day, start_time=slot)

    def test_notification_failure_rolls_back_request_and_decision(self):
        with patch.object(Notification.objects, "create", side_effect=RuntimeError), self.assertRaises(RuntimeError):
            request_slot(self.student.user, self.teacher, self.day, time(10), "")
        self.assertFalse(Reservation.objects.exists())
        self.book()
        with patch.object(Notification.objects, "create", side_effect=RuntimeError), self.assertRaises(RuntimeError):
            change_status(self.teacher.user, "instructor", Reservation.objects.get().pk, "approve")
        self.assertEqual(Reservation.objects.get().status, Status.PENDING)


class NotificationTests(OfficeFixture, TestCase):
    def exam(self, offset=1):
        day = self.now.date() + timedelta(days=offset)
        return CalendarEvent.objects.create(
            department=self.department, term=self.term, offering=self.course, title="Oral test",
            start_date=day, end_date=day, start_time=time(14), end_time=time(15),
        )

    def test_notification_privacy_read_and_read_all(self):
        self.book()
        self.book(slot="11:00")
        latest = Notification.objects.first()
        mark = reverse("notification-read", args=[latest.pk])
        center = reverse("notifications")
        self.client.force_login(self.other_teacher.user)
        self.assertContains(self.client.get(center), "No notifications yet")
        self.assertNotContains(self.client.post(reverse("notification-preview")), "Sam")
        self.assertEqual(self.client.post(mark).status_code, 404)
        self.client.post(reverse("notifications-read-all"))
        self.client.force_login(self.teacher.user)
        page = self.client.get(center)
        self.assertContains(page, "2 unread")
        self.assertEqual(page.context["notices"][0], latest)
        self.assertEqual(self.client.get(mark).status_code, 405)
        self.client.post(mark)
        self.assertContains(self.client.post(reverse("notification-preview")), "1 unread")
        self.client.post(reverse("notifications-read-all"))
        self.assertFalse(Notification.objects.filter(read_at=None).exists())
        self.assertContains(self.client.get(center), "0 unread")

    def test_exam_windows_visibility_and_idempotency(self):
        self.exam()
        self.exam(7)
        self.exam(2)
        self.client.force_login(self.student.user)
        for run in range(2):
            preview = self.client.post(reverse("notification-preview"))
            self.assertContains(preview, "2 unread")
            self.assertContains(preview, "data-new-reminders", count=1 - run)
            call_command("generate_reminders", stdout=StringIO())
        for user in (self.student.user, self.teacher.user):
            self.assertCountEqual(Notification.objects.filter(recipient=user).values_list("kind", flat=True),
                                  [Kind.EXAM_WEEK, Kind.EXAM_DAY])
        self.assertEqual(Notification.objects.count(), 4)
        self.clock.return_value = self.now + timedelta(days=6)
        call_command("generate_reminders", stdout=StringIO())
        self.assertEqual(Notification.objects.count(), 6)

    def test_read_only_history_and_csrf_protected_reminder_check(self):
        self.exam()
        self.client.force_login(self.student.user)
        self.client.get(reverse("notifications"))
        self.assertEqual(self.client.get(reverse("notification-preview")).status_code, 405)
        self.assertFalse(Notification.objects.exists())
        response = self.client.post(reverse("notification-preview"), {"refresh": "1"})
        self.assertRedirects(response, reverse("notifications"))
        self.assertEqual(Notification.objects.get().kind, Kind.EXAM_DAY)

    def test_reschedule_enrollment_change_and_deletion(self):
        exam = self.exam()
        self.client.force_login(self.student.user)
        center = reverse("notifications")
        self.client.post(reverse("notification-preview"))
        self.assertContains(self.client.get(center), "Oral test")
        exam.start_date = exam.end_date = self.day + timedelta(days=2)
        exam.save()
        self.assertNotContains(self.client.get(center), "Oral test")
        exam.start_date = exam.end_date = self.day
        exam.start_time = time(13)
        exam.save()
        self.client.post(reverse("notification-preview"))
        page = self.client.get(center)
        self.assertContains(page, "13:00")
        self.assertNotContains(page, "14:00")
        self.assertContains(page, "1 unread")
        Enrollment.objects.filter(offering=self.course).delete()
        self.assertNotContains(self.client.get(center), "Oral test")
        exam.delete()
        self.assertFalse(Notification.objects.exists())

    def test_only_approved_meetings_remind_both_and_cancel_hides_reminder(self):
        self.book()
        row = Reservation.objects.get()
        call_command("generate_reminders", stdout=StringIO())
        reminders = Notification.objects.filter(kind=Kind.OFFICE_DAY)
        self.assertFalse(reminders.exists())
        self.decide(self.teacher.user, "approve", row)
        for _ in range(2):
            call_command("generate_reminders", stdout=StringIO())
            generate_reminders(self.teacher.user)
        self.assertCountEqual(reminders.values_list("recipient", flat=True),
                              [self.student.user_id, self.teacher.user_id])
        self.decide(self.teacher.user, "cancel", row)
        for user in (self.student.user, self.teacher.user):
            self.client.force_login(user)
            self.assertNotContains(self.client.get(reverse("notifications")), Kind.OFFICE_DAY.label)


class ConcurrentReservationTests(OfficeFixture, TransactionTestCase):
    def race(self, operation, contenders):
        barrier = Barrier(2, timeout=10)

        def run(value):
            try:
                barrier.wait()
                operation(value)
                return True
            except ValidationError:
                return False
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(run, contenders), [True, False])

    def test_racing_students_and_decisions(self):
        Enrollment.objects.create(student=self.peer, offering=self.course)
        self.race(lambda pupil: request_slot(pupil.user, self.teacher, self.day, time(10), ""),
                  [self.peer, self.student])
        row = Reservation.objects.get()
        self.race(lambda action: change_status(self.teacher.user, "instructor", row.pk, action),
                  ["approve", "reject"])
        row.refresh_from_db()
        self.assertIn(row.status, (Status.APPROVED, Status.REJECTED))
        self.assertEqual(Notification.objects.count(), 2)

    def test_same_student_racing_for_two_instructors(self):
        self.race(lambda teacher: request_slot(self.student.user, teacher, self.day, time(10), ""),
                  [self.teacher, self.other_teacher])
        self.assertEqual(Reservation.objects.count(), 1)
        self.assertEqual(Notification.objects.count(), 1)
