from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .models import Assessment


class DataViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", stdout=StringIO())

    def test_student_data_for_charts_is_escaped_and_personal(self):
        self.client.force_login(get_user_model().objects.get(username="demo_elif"))
        Assessment.objects.filter(title="Midterm").update(title='</script><img src=x>')
        page = self.client.get(reverse("student-dashboard"))
        self.assertContains(page, 'data-view="program"')
        self.assertContains(page, 'data-value="90"')
        self.assertContains(page, '&lt;/script&gt;&lt;img src=x&gt;')
        self.assertNotContains(page, "DEMO002")
        self.assertNotContains(page, "</script><img src=x>")

    def test_comparison_rows_keep_zero_and_absence_distinct(self):
        self.client.force_login(get_user_model().objects.get(username="demo_instructor"))
        exam = Assessment.objects.get(title="Midterm")
        exam.grades.update(score=0)
        page = self.client.get(reverse("assessment-grades", args=[exam.offering_id, exam.pk]))
        self.assertContains(page, 'data-view="roster"')
        self.assertContains(page, 'data-number="DEMO002"')
        self.assertContains(page, 'data-value="0"', count=1)
        self.assertContains(page, 'data-band="missing"', count=1)
