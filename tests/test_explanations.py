from unittest import TestCase

import numpy as np
import pandas as pd

from queens_sales.experiments import estimator
from queens_sales.explain import explain_prediction


class ExplanationTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.background = pd.DataFrame([
            {"lotarea": 1000 + i * 100, "bldgarea": 500 + i * 100,
             "unitsres": 1 if i < 20 else 2, "building_age": 80 - i,
             "zipcode": "11370" if i % 2 else "11371",
             "bldgclass": "A5" if i < 20 else "B1"}
            for i in range(40)
        ])
        cls.model = estimator({"model": "forest"}).set_params(model__n_estimators=12)
        cls.model.fit(cls.background, [int(i >= 20) for i in range(40)])

    def test_groups_categories_and_reconstructs_both_low_and_high_predictions(self):
        for row_index in (0, 39):
            with self.subTest(row_index=row_index):
                result = explain_prediction(self.model, self.background.iloc[[row_index]], self.background)
                self.assertEqual({f["feature"] for f in result["factors"]}, set(self.background.columns))
                total = result["reference_probability"] + sum(f["contribution_percentage_points"] for f in result["factors"]) / 100
                self.assertAlmostEqual(total, result["probability_above_median"], places=6)
                self.assertAlmostEqual(result["reference_probability"], self.model.predict_proba(self.background)[:, 1].mean(), places=6)
                direction = "down" if row_index == 0 else "up"
                self.assertEqual(result["factors"][0]["direction"], direction)

    def test_explains_unseen_categories_and_imputed_numeric_inputs(self):
        home = self.background.iloc[[0]].copy()
        home["zipcode"] = "99999"
        home["bldgclass"] = "UNKNOWN"
        home["lotarea"] = np.nan
        result = explain_prediction(self.model, home, self.background)
        self.assertAlmostEqual(result["reconstructed_probability"], result["probability_above_median"], places=6)

    def test_boosting_subset_explanations_reconstruct_both_class_probabilities(self):
        columns = ["lotarea", "bldgarea", "bldgclass"]
        background = self.background[columns]
        model = estimator({"model": "boosting", "features": columns}).set_params(model__n_estimators=12)
        model.fit(background, [int(i >= 20) for i in range(40)])
        for row_index, positive_label in ((0, 1), (39, 1), (0, 0)):
            with self.subTest(row_index=row_index, positive_label=positive_label):
                result = explain_prediction(model, background.iloc[[row_index]], background, positive_label)
                self.assertEqual({f["feature"] for f in result["factors"]}, set(columns))
                total = result["reference_probability"] + sum(f["contribution_percentage_points"] for f in result["factors"]) / 100
                self.assertAlmostEqual(total, result["probability_above_median"], places=6)
                self.assertAlmostEqual(result["reference_probability"], model.predict_proba(background)[:, positive_label].mean(), places=6)
