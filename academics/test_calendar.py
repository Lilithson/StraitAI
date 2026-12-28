from datetime import date
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from academics.models import AcademicTerm, CalendarEvent, CourseOffering, Department


class CalendarTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for command in ("seed_demo", "seed_calendar", "seed_calendar"):
            call_command(command, stdout=StringIO())
        cls.term = AcademicTerm.objects.get()
        cls.department = Department.objects.get()
        cls.quiz = CalendarEvent.objects.get(title="Quiz")
        cls.url = reverse("calendar")

    def login(self, username):
        self.client.force_login(get_user_model().objects.get(username=username))

    def test_term_dates_and_cross_month_events(self):
        self.login("demo_elif")
        self.assertEqual(CalendarEvent.objects.count(), 11)
        page = self.client.get(self.url, {"view": "academic"})
        self.assertContains(page, "Term begins")
        self.assertContains(page, "Term ends")
        self.assertContains(page, "Winter break")
        self.assertNotContains(page, "Midterm</a>")
        page = self.client.get(self.url, {"month": "2027-01-01", "day": "2027-01-02"})
        self.assertEqual([item.title for item in page.context["entries"]], ["Winter break"])
        self.assertEqual(self.client.get(self.url, {"month": "invalid"}).status_code, 200)

    def test_exam_visibility_and_direct_access(self):
        for username, count in (("demo_head", 4), ("demo_instructor", 4),
                                ("demo_student", 4), ("demo_elif", 2)):
            with self.subTest(username=username):
                self.login(username)
                page = self.client.get(self.url, {"view": "exams"})
                self.assertEqual(len(page.context["entries"]), count)
                self.assertContains(page, "CSE311")
                if username == "demo_elif":
                    self.assertNotContains(page, "CSE321")
                    self.assertEqual(self.client.get(
                        reverse("calendar-detail", args=[self.quiz.pk])
                    ).status_code, 404)
                if username != "demo_head":
                    self.assertEqual(self.client.post(reverse("calendar-add")).status_code, 403)
                    self.assertEqual(self.client.post(
                        reverse("calendar-delete", args=[self.quiz.pk])
                    ).status_code, 403)

    def test_month_bands_keep_overlaps_aligned_and_label_only_endpoints(self):
        self.login("demo_head")
        CalendarEvent.objects.create(
            department=self.department, term=self.term, title="Grade submission",
            start_date=date(2027, 1, 11), end_date=date(2027, 1, 27),
        )
        page = self.client.get(self.url, {"month": "2027-01-01", "day": "2027-01-18"})
        weeks = page.context["weeks"]
        finals = [band for week in weeks for band in week["bands"]
                  if band["item"].title == "Final exam period"]
        self.assertEqual([(band["first"], band["last"], band["starts"], band["ends"])
                          for band in finals], [(1, 7, True, False), (1, 5, False, True)])
        self.assertEqual(finals[0]["item"].lane, finals[1]["item"].lane)
        self.assertContains(page, ">Final exam period</span>", count=1)
        self.assertContains(page, ">Final exam period · Ends</span>", count=1)
        entries = page.context["entries"]
        self.assertEqual([item.title for item in entries], ["Final exam period", "Grade submission"])
        self.assertNotEqual(entries[0].color, entries[1].color)
        self.assertNotEqual(entries[0].lane, entries[1].lane)
        self.assertContains(page, "calendar-band color-exam", count=2)

    def test_head_cannot_manage_another_department(self):
        head = get_user_model().objects.create_user(username="other_head")
        Department.objects.create(head=head, name="Physics", code="PHY")
        self.client.force_login(head)
        self.assertNotContains(self.client.get(self.url, {"view": "academic"}), "Winter break")
        self.assertEqual(self.client.get(reverse("calendar-edit", args=[self.quiz.pk])).status_code, 404)
        page = self.client.post(reverse("calendar-add") + "?type=exam", {
            "offering": self.quiz.offering_id, "title": "Retake", "start_date": "2027-01-21",
            "start_time": "10:00", "end_time": "12:00", "location": "Room 1",
        })
        self.assertIn("offering", page.context["form"].errors)

    def test_create_edit_delete_exam_and_validate_times(self):
        self.login("demo_head")
        data = {
            "offering": CourseOffering.objects.get(course__code="CSE311").pk,
            "title": "Retake", "start_date": "2027-01-21", "start_time": "10:00",
            "end_time": "09:00", "location": "Room 1",
        }
        url = reverse("calendar-add") + "?type=exam"
        self.assertIn("end_time", self.client.post(url, data).context["form"].errors)
        data["end_time"] = "12:00"
        data["start_date"] = "2027-02-01"
        self.assertIn("start_date", self.client.post(url, data).context["form"].errors)
        data["start_date"] = "2027-01-21"
        self.assertEqual(self.client.post(url, data).status_code, 302)
        exam = CalendarEvent.objects.get(title="Retake")
        self.assertEqual(exam.department, self.department)
        self.assertEqual(exam.term, self.term)
        self.assertEqual(exam.start_date, exam.end_date)
        data["start_date"] = "2027-01-22"
        self.assertEqual(self.client.post(reverse("calendar-edit", args=[exam.pk]), data).status_code, 302)
        exam.refresh_from_db()
        self.assertEqual(exam.end_date, date(2027, 1, 22))
        delete = reverse("calendar-delete", args=[exam.pk])
        self.assertEqual(self.client.get(delete).status_code, 405)
        self.assertEqual(self.client.post(delete).status_code, 302)
        self.assertFalse(CalendarEvent.objects.filter(pk=exam.pk).exists())

    def test_single_day_academic_event_and_duplicate(self):
        self.login("demo_head")
        data = {"department": self.department.pk, "term": self.term.pk,
                "title": "Orientation", "start_date": "2026-09-02"}
        url = reverse("calendar-add")
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.assertEqual(CalendarEvent.objects.get(title="Orientation").end_date, date(2026, 9, 2))
        self.assertTrue(self.client.post(url, data).context["form"].non_field_errors())
