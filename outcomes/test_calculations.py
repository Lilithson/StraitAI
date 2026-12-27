from decimal import Decimal

from django.test import SimpleTestCase

from .calculations import weighted_average


class WeightedAverageTests(SimpleTestCase):
    def test_missing_zero_and_empty_contributions(self):
        self.assertIsNone(weighted_average([]))
        self.assertIsNone(weighted_average([(None, 3), (80, 0)]))
        self.assertEqual(weighted_average([(None, 3), (0, 2)]), Decimal(0))
        self.assertEqual(weighted_average([(90, 3), (None, 2)]), Decimal(90))

    def test_invalid_scores_and_weights_are_rejected(self):
        for score, weight in ((-1, 1), (101, 1), (80, -1), (80, Decimal("NaN")),
                              (Decimal("Infinity"), 1), (None, -1)):
            with self.subTest(score=score, weight=weight), self.assertRaises(ValueError):
                weighted_average([(score, weight)])

    def test_fractional_and_percentage_weights_are_equivalent(self):
        fractional = weighted_average([(90, Decimal("0.6")), (80, Decimal("0.4"))])
        self.assertEqual(fractional, weighted_average([(90, 60), (80, 40)]))
        self.assertEqual(fractional, Decimal(86))
