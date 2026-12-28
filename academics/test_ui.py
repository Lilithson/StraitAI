from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .models import Assessment, Grade


class WorkspacePresentationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", stdout=StringIO())
        cls.exam = Assessment.objects.get(title="Midterm")

    def sign_in(self, username):
        user = get_user_model().objects.get(username=username)
        self.client.force_login(user)
        return user

    def test_workspace_navigation_tracks_the_authorized_page(self):
        for username, route, role in (
            ("demo_elif", "student-dashboard", "Student"),
            ("demo_instructor", "instructor-dashboard", "Instructor"),
            ("demo_head", "department-dashboard", "Department Head"),
        ):
            with self.subTest(role=role):
                self.sign_in(username)
                page = self.client.get(reverse(route))
                self.assertContains(page, f'aria-label="{role} navigation"')
                self.assertContains(page, 'aria-current="page"', count=1)
                self.assertContains(page, 'href="#content"')
                if role == "Department Head":
                    self.assertContains(page, reverse("admin:academics_academicterm_changelist"))
                else:
                    self.assertNotContains(page, reverse("admin:index"))

    def test_forbidden_request_never_renders_the_requested_role_navigation(self):
        self.sign_in("demo_elif")
        page = self.client.get(reverse("instructor-dashboard"))
        self.assertNotContains(page, "Instructor navigation", status_code=403)
        self.assertNotContains(page, reverse("admin:index"), status_code=403)

    def test_guides_follow_signed_in_role_and_link_to_authorized_workflows(self):
        url = reverse("how-to-use")
        self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}")
        users = get_user_model().objects
        users.create_superuser(username="guide-admin")
        for username, role, topic, route in (
            ("demo_elif", "student", "Understand your scores", "student-outcomes"),
            ("demo_instructor", "instructor", "Enter or import grades", "instructor-dashboard"),
            ("demo_head", "department", "Manage academic records", "admin:academics_enrollment_changelist"),
            ("guide-admin", "superuser", "Import records from CSV", "bulk-import"),
        ):
            with self.subTest(role=role):
                self.sign_in(username)
                page = self.client.get(url, {"role": "superuser"})
                self.assertTemplateUsed(page, f"guides/{role}.html")
                self.assertContains(page, topic)
                self.assertContains(page, f'href="{reverse(route)}"')
                self.assertContains(page, 'aria-current="page"', count=1)
                self.assertEqual(self.client.get(reverse(route)).status_code, 200)
                if role != "superuser":
                    self.assertNotContains(page, reverse("bulk-import"))
        self.assertEqual(self.client.post(url).status_code, 405)

    def test_guide_without_workspace_only_shows_access_instructions(self):
        user = get_user_model().objects.create_user(username="unassigned")
        self.client.force_login(user)
        page = self.client.get(reverse("how-to-use"))
        self.assertTemplateUsed(page, "guides/access.html")
        self.assertNotContains(page, reverse("admin:index"))
        self.assertNotContains(page, reverse("student-dashboard"))

    def test_grade_error_keeps_the_original_score_and_describes_the_error(self):
        self.sign_in("demo_instructor")
        grade = Grade.objects.get(assessment=self.exam)
        url = reverse("grade-entry", args=[self.exam.offering_id, self.exam.pk, grade.enrollment_id])
        page = self.client.post(url, {"original_score": "90.00", "score": "101"})
        self.assertContains(page, 'role="alert"')
        self.assertContains(page, 'aria-invalid="true"')
        self.assertContains(page, 'name="original_score" value="90.00"')
        self.assertContains(page, 'id="id_score_error"')

    def test_recorded_zero_has_a_meter_but_missing_grades_do_not(self):
        self.sign_in("demo_instructor")
        self.exam.grades.update(score=0)
        page = self.client.get(reverse("assessment-grades", args=[self.exam.offering_id, self.exam.pk]))
        self.assertContains(page, '<meter ', count=1)
        self.assertContains(page, 'value="0"')
        self.assertContains(page, "0.00")
        self.assertContains(page, "Not entered")

    def test_admin_keeps_django_controls_and_limits_staff_links(self):
        self.sign_in("demo_head")
        page = self.client.get(reverse("admin:academics_enrollment_changelist"))
        self.assertContains(page, "straitai/admin")
        self.assertContains(page, reverse("admin:academics_enrollment_add"))
        self.assertNotContains(page, reverse("admin:auth_user_changelist"))
