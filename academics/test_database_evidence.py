from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class DatabaseEvidenceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.admin = users.create_superuser(username="evidence-admin")
        cls.staff = users.create_user(username="limited-staff", is_staff=True)
        cls.student = users.create_user(username="ordinary-account")
        cls.url = reverse("database-evidence")

    def test_evidence_and_navigation_require_administrator_access(self):
        self.assertRedirects(self.client.get(self.url), f"{reverse('admin:login')}?next={self.url}")
        for user in (self.student, self.staff):
            self.client.force_login(user)
            self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertNotContains(self.client.get(reverse("admin:index")), self.url)

    def test_evidence_is_fixed_read_only_and_never_queries_academic_records(self):
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("admin:index")), self.url)
        with self.assertNumQueries(2):  # Session and user only.
            page = self.client.get(self.url, {"students": "999", "refresh": "1"})
        self.assertIn("no-store", page["Cache-Control"])
        for text in ("Synthetic data", "2.6490 ms", "0.0375 ms", "10.1762 ms", "401 shared", "99,007"):
            self.assertContains(page, text)
        self.assertNotContains(page, "999 students")
        self.assertEqual(self.client.post(self.url).status_code, 405)
