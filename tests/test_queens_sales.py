from datetime import date, timedelta
from decimal import Decimal
from unittest import TestCase

from queens_sales.build_training import Sale, label_against_history
from queens_sales.features import FEATURE_NAMES, build_features


class LabelTests(TestCase):
    def setUp(self):
        self.sale = Sale("4009490034", date(2025, 6, 15), Decimal("500000"))
        self.comparables = [(date(2024, 6, 15), Decimal("500000"))] + [
            (date(2025, 6, 14) - timedelta(days=index), Decimal("500000")) for index in range(19)
        ]

    def test_includes_anniversary_and_labels_median_tie_zero(self):
        self.assertEqual(label_against_history(self.sale, sorted(self.comparables)), 0)

    def test_excludes_sale_day_and_sale_before_anniversary(self):
        outside = [(date(2025, 6, 15), Decimal("490000")), (date(2024, 6, 14), Decimal("490000"))]
        self.assertIsNone(label_against_history(self.sale, sorted(self.comparables[1:] + outside)))

    def test_price_strictly_above_median_gets_one(self):
        sale = Sale(self.sale.bbl, self.sale.sold_on, Decimal("500001"))
        self.assertEqual(label_against_history(sale, sorted(self.comparables)), 1)


class FeatureTests(TestCase):
    def test_keeps_a3_order_zip_and_request_date(self):
        lot = {"lotarea": "1800", "bldgarea": "1224", "unitsres": "1", "yearbuilt": "1945", "zipcode": "11370", "bldgclass": "A5"}
        features = build_features(lot, date(2025, 6, 15))
        self.assertEqual(tuple(features), FEATURE_NAMES)
        self.assertEqual(features["building_age"], 80)
        self.assertEqual(features["zipcode"], "11370")
        lot["yearbuilt"] = "0"
        self.assertIsNone(build_features(lot, date(2025, 6, 15))["building_age"])
