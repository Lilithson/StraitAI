from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class AdminLoginTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = get_user_model().objects.create_superuser(
            username="local-admin", password="demo-admin-password"
        )
        cls.member = get_user_model().objects.create_user(
            username="local-member", password="demo-member-password"
        )

    def test_anonymous_admin_entry_renders_login_and_preserves_destination(self):
        target = reverse("admin:auth_user_changelist")
        response = self.client.get(target, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "admin/login.html")
        self.assertEqual(response.context["next"], target)
        self.assertContains(response, 'name="username"')
        self.assertContains(response, 'name="csrfmiddlewaretoken"')

    def test_staff_login_returns_to_admin_and_keeps_session(self):
        target = reverse("admin:auth_user_changelist")
        response = self.client.post(reverse("admin:login"), {
            "username": self.admin.username, "password": "demo-admin-password", "next": target,
        })
        self.assertRedirects(response, target)
        self.assertEqual(self.client.session["_auth_user_id"], str(self.admin.pk))
        self.assertRedirects(self.client.get(reverse("admin:login")), reverse("admin:index"))

    def test_non_staff_login_is_rejected_without_a_session(self):
        response = self.client.post(reverse("admin:login"), {
            "username": self.member.username, "password": "demo-member-password",
        })
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].non_field_errors())
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_external_redirect_is_ignored(self):
        response = self.client.post(reverse("admin:login"), {
            "username": self.admin.username, "password": "demo-admin-password",
            "next": "https://outside.example.test/",
        })
        self.assertRedirects(response, reverse("home"), fetch_redirect_response=False)
