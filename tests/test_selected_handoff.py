import json
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import joblib
import pandas as pd

from queens_sales.experiments import training_table_sha256
from queens_sales.features import build_features
from queens_sales.select_model import export_selected


class SelectedHandoffTests(TestCase):
    def test_export_reloads_three_inputs_and_never_fits_or_scores_holdout(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            data, study, output = root / "data", root / "study", root / "handoff"
            data.mkdir()
            study.mkdir()
            lot = {"lotarea": "1800", "bldgarea": "1224", "unitsres": "1", "yearbuilt": "1945", "zipcode": "11370", "bldgclass": "A5"}
            rows = [{"bbl": str(month * 100 + day), "sale_date": f"2025-{month:02d}-{day:02d}",
                     **build_features(lot, date(2025, month, day)), "bldgarea": day * 100,
                     "bldgclass": "A5" if day % 2 else "B1", "label": day % 2}
                    for month in range(1, 7) for day in range(1, 9)]
            # Any accidental holdout training/scoring encounters invalid numeric inputs/labels.
            rows.append({**rows[0], "sale_date": "2025-07-01", "lotarea": "DO_NOT_SCORE", "label": 999})
            table = data / "training.csv"
            pd.DataFrame(rows).to_csv(table, index=False)
            example = {"bbl": "4009490034", "sale_date": "2025-04-14", "lot": lot,
                       "features": build_features(lot, date(2025, 4, 14))}
            (data / "example-input.json").write_text(json.dumps(example))
            parameters = {"n_estimators": 4, "max_depth": 2, "min_samples_leaf": 2}
            config = {"id": "boosting--size-type", "model": "boosting", "features": ["lotarea", "bldgarea", "bldgclass"], "parameters": [parameters]}
            result = {"identity": {"training_table_sha256": training_table_sha256(table)}, "config": config,
                      "mean_brier": 0.2, "folds": [{"month": m, "best_parameters": {f"model__{k}": v for k, v in parameters.items()}} for m in (4, 5, 6)]}
            (study / "boosting--size-type.json").write_text(json.dumps(result))
            metadata = export_selected(study, data, output)
            saved_example = json.loads((output / "example.json").read_text())
            self.assertEqual(list(saved_example["features"]), ["lotarea", "bldgarea", "bldgclass"])
            self.assertEqual(metadata["training_rows"], 48)
            model = joblib.load(output / "model.joblib")
            probability = model.predict_proba(pd.DataFrame([saved_example["features"]]))[0, 1]
            self.assertEqual(probability, saved_example["prediction"]["probability_above_median"])
            explanation = json.loads((output / "explanation.json").read_text())
            self.assertAlmostEqual(explanation["reconstructed_probability"], probability, places=6)
            self.assertIsNone(json.loads((output / "evaluation.json").read_text())["holdout_brier"])
            self.assertFalse((output / "holdout.json").exists())
            with self.assertRaises(FileExistsError):
                export_selected(study, data, output)
