from decimal import Decimal

from django.template.loader import render_to_string
from django.test import SimpleTestCase


class ScorePresentationTests(SimpleTestCase):
    def render_score(self, value, **options):
        return render_to_string("shared/score.html", {"value": value, **options})

    def test_grade_band_boundaries_preserve_the_score(self):
        for score, band in (
            ("0.00", "pink"),
            ("59.99", "pink"),
            ("60.00", "orange"),
            ("69.99", "orange"),
            ("70.00", "green"),
            ("79.99", "green"),
            ("80.00", "indigo"),
            ("89.99", "indigo"),
            ("90.00", "violet"),
            ("100.00", "violet"),
        ):
            with self.subTest(score=score):
                html = self.render_score(Decimal(score), grade=True)
                self.assertIn(f'data-band="{band}"', html)
                self.assertIn(f"<span>{score}</span>", html)
                self.assertNotIn('class="marker"', html)

    def test_missing_grade_and_unavailable_outcome_have_distinct_labels(self):
        for grade, label in ((True, "Not entered"), (False, "No data")):
            with self.subTest(grade=grade):
                html = self.render_score(None, grade=grade, target=80)
                self.assertIn(label, html)
                self.assertIn('data-band="missing"', html)
                self.assertNotIn("<meter", html)
                self.assertNotIn("0.00", html)
                self.assertNotIn('class="marker"', html)

    def test_zero_is_a_valid_target_and_does_not_change_the_band(self):
        html = self.render_score(Decimal("63.5"), target=0)
        self.assertIn('data-band="orange"', html)
        self.assertIn("left: 0%", html)
        self.assertIn("<span>63.5</span>", html)

    def test_compact_breakdown_preserves_six_decimal_places(self):
        html = self.render_score(Decimal("82.857143"), exact=True, compact=True)
        self.assertIn("<span>82.857143</span>", html)
        self.assertNotIn("<meter", html)
