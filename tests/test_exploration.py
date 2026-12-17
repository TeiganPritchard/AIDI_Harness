from unittest import TestCase

import pandas as pd

from queens_sales.experiments import development_rows, feature_names
from queens_sales.exploration import chronological_folds, evaluate, metrics, shortlist


class ExplorationTests(TestCase):
    def setUp(self):
        self.table = pd.DataFrame([
            {"sale_date": pd.Timestamp(2025, month, day), "bbl": str(month * 100 + day),
             "label": day % 2, "bldgarea": 500 + day * 100, "bldgclass": "A5" if day % 2 else "B1"}
            for month in range(1, 7) for day in range(1, 9)
        ])
        self.config = {"id": "small-tree", "model": "tree", "features": ["bldgarea", "bldgclass"],
                       "parameters": [{"max_depth": 2, "min_samples_leaf": 2}]}

    def test_folds_preserve_time_and_rolling_window(self):
        for train, test in chronological_folds(self.table, (4, 5, 6), window=3):
            self.assertLess(self.table.iloc[train].sale_date.max(), self.table.iloc[test].sale_date.min())
            self.assertEqual(self.table.iloc[train].sale_date.dt.month.nunique(), 3)
        contaminated = pd.concat([self.table, self.table.iloc[[0]].assign(sale_date=pd.Timestamp("2025-07-01"))])
        with self.assertRaises(ValueError):
            chronological_folds(contaminated, (4, 5, 6))
        pd.testing.assert_frame_equal(development_rows(contaminated), self.table)

    def test_june_labels_cannot_change_june_tuning_or_threshold(self):
        original = evaluate(self.config, self.table, [0.3, 0.5, 0.7], window=3)
        changed = self.table.copy()
        june = changed.sale_date.dt.month == 6
        changed.loc[june, "label"] = 1 - changed.loc[june, "label"]
        modified = evaluate(self.config, changed, [0.3, 0.5, 0.7], window=3)
        first, second = original["folds"][-1], modified["folds"][-1]
        self.assertEqual(first["best_parameters"], second["best_parameters"])
        self.assertEqual(first["inner_selected_threshold"], second["inner_selected_threshold"])
        self.assertEqual(first["inner_search"], second["inner_search"])
        self.assertNotEqual(first["at_050"]["brier"], second["at_050"]["brier"])
        for fold in original["folds"]:
            for inner in fold["inner_folds"]:
                self.assertLess(inner["train"]["last_date"], inner["test"]["first_date"])
                self.assertLess(inner["test"]["last_date"], fold["test"]["first_date"])

    def test_threshold_changes_classes_but_not_probability_metrics(self):
        low = metrics([0, 1, 0, 1], [0.2, 0.4, 0.6, 0.8], 0.3)
        high = metrics([0, 1, 0, 1], [0.2, 0.4, 0.6, 0.8], 0.7)
        for name in ("brier", "roc_auc", "log_loss"):
            self.assertEqual(low[name], high[name])
        self.assertNotEqual(low["recall"], high["recall"])

    def test_simplicity_only_wins_inside_confirmed_gap(self):
        def candidate(name, count, brier):
            return {"config": {"id": name, "model": "tree"}, "features": list(range(count)), "mean_brier": brier}
        selection = shortlist([candidate("best", 6, 0.19), candidate("small", 3, 0.195),
                               candidate("too-weak", 1, 0.196)], 0.005)
        self.assertEqual(selection["raw_best"], "best")
        self.assertEqual(selection["simplicity_recommendation"], "small")
        self.assertNotIn("too-weak", selection["eligible"])
        with self.assertRaises(ValueError):
            feature_names({"features": ["sale_price"]})
        with self.assertRaises(ValueError):
            feature_names({"features": ["bldgarea", "bldgarea"]})
