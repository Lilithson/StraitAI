from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from academics.models import Department


class AuthenticationAndRoleAccessTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.student = user_model.objects.create_user(
            username="student", email="student@example.test", password="correct-horse-battery"
        )
        student_group, _ = Group.objects.get_or_create(name="Student")
        self.student.groups.add(student_group)
        self.other_student = user_model.objects.create_user(
            username="other", email="other@example.test", password="correct-horse-battery"
        )
        self.other_student.groups.add(student_group)
        instructor_group, _ = Group.objects.get_or_create(name="Instructor")
        self.instructor = user_model.objects.create_user(
            username="instructor", password="correct-horse-battery"
        )
        self.instructor.groups.add(instructor_group)
        self.head = user_model.objects.create_user(
            username="head", password="correct-horse-battery"
        )
        self.department = Department.objects.create(
            code="CSE", name="Computer Engineering", head=self.head
        )

    def test_login_routes_to_role_workspace_and_rejects_unknown_next(self):
        response = self.client.post(
            reverse("login"),
            {"username": "student", "password": "correct-horse-battery", "next": "https://bad.test"},
        )
        self.assertRedirects(response, reverse("student-dashboard"), fetch_redirect_response=False)

    def test_instructor_and_head_login_to_their_workspaces(self):
        response = self.client.post(
            reverse("login"),
            {"username": "instructor", "password": "correct-horse-battery"},
        )
        self.assertRedirects(response, reverse("instructor-dashboard"), fetch_redirect_response=False)
        self.client.post(reverse("logout"))
        response = self.client.post(
            reverse("login"),
            {"username": "head", "password": "correct-horse-battery"},
        )
        self.assertRedirects(response, reverse("department-dashboard"), fetch_redirect_response=False)

    def test_bad_password_does_not_authenticate(self):
        response = self.client.post(
            reverse("login"), {"username": "student", "password": "wrong"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_role_workspaces_require_matching_role(self):
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(reverse("student-dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("instructor-dashboard")).status_code, 403)
        self.assertEqual(self.client.get(reverse("department-dashboard")).status_code, 403)

    def test_instructor_and_department_head_workspaces_are_scoped(self):
        self.client.force_login(self.instructor)
        self.assertEqual(self.client.get(reverse("instructor-dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("department-dashboard")).status_code, 403)
        self.client.force_login(self.head)
        self.assertEqual(self.client.get(reverse("department-dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("instructor-dashboard")).status_code, 403)

    def test_student_profile_is_owned_by_authenticated_user(self):
        self.client.force_login(self.student)
        dashboard = self.client.get(reverse("student-dashboard"))
        self.assertContains(dashboard, reverse("student-profile", args=(self.student.pk,)))
        response = self.client.get(reverse("student-profile", args=(self.student.pk,)))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.student.email)
        self.assertNotContains(response, self.other_student.email)
        response = self.client.get(reverse("student-profile", args=(self.other_student.pk,)))
        self.assertEqual(response.status_code, 404)
        self.assertNotContains(response, self.other_student.email, status_code=404)

    def test_department_workspace_only_shows_assigned_departments(self):
        Department.objects.create(code="BIO", name="Biology")
        self.client.force_login(self.head)
        response = self.client.get(reverse("department-dashboard"))
        self.assertContains(response, self.department.name)
        self.assertNotContains(response, "Biology")

    def test_sign_out_requires_csrf_token(self):
        client = self.client_class(enforce_csrf_checks=True)
        client.force_login(self.student)
        self.assertEqual(client.post(reverse("logout")).status_code, 403)
        self.assertIn("_auth_user_id", client.session)

    def test_logout_requires_post_and_ends_session(self):
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        response = self.client.post(reverse("logout"))
        self.assertRedirects(response, reverse("login"), fetch_redirect_response=False)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_anonymous_dashboard_redirects_to_login(self):
        response = self.client.get(reverse("student-dashboard"))
        self.assertRedirects(response, f"{reverse('login')}?next={reverse('student-dashboard')}", fetch_redirect_response=False)

    def test_roleless_account_is_denied(self):
        roleless = get_user_model().objects.create_user(
            username="roleless", password="correct-horse-battery"
        )
        self.client.force_login(roleless)
        self.assertEqual(self.client.get(reverse("home")).status_code, 403)
        self.assertEqual(self.client.get(reverse("student-dashboard")).status_code, 403)

    def test_student_cannot_post_to_instructor_workspace(self):
        self.client.force_login(self.student)
        response = self.client.post(reverse("instructor-dashboard"), {"user_id": self.other_student.pk})
        self.assertEqual(response.status_code, 403)

    def test_login_form_requires_csrf_token(self):
        client = self.client_class(enforce_csrf_checks=True)
        response = client.post(
            reverse("login"),
            {"username": "student", "password": "correct-horse-battery"},
        )
        self.assertEqual(response.status_code, 403)
