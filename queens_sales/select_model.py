"""Export the student-selected development model without rescoring the used holdout."""

import argparse
import json
from datetime import date
from pathlib import Path

import joblib
import pandas as pd
import sklearn
from sklearn.inspection import permutation_importance
from sklearn.model_selection import GridSearchCV
from threadpoolctl import threadpool_limits

from .experiments import development_rows, estimator, feature_names, load_table, training_table_sha256
from .explain import explain_prediction
from .exploration import chronological_folds
from .features import build_features
from .finalize import handoff_directory, write_json


DEFAULT_OUTPUT = Path("artifacts/a4-boosting")


def export_selected(study, data_dir, output):
    if output.exists():
        raise FileExistsError(f"{output} already exists; verify the saved handoff or use a new output directory.")
    candidate = "boosting--size-type"
    result = json.loads((study / f"{candidate}.json").read_text())
    table_path = data_dir / "training.csv"
    table_hash = training_table_sha256(table_path)
    if table_hash != result["identity"]["training_table_sha256"]:
        raise ValueError("The saved experiment must match the training table.")
    config = result["config"]
    columns = feature_names(config)
    if config["model"] != "boosting" or columns != ["lotarea", "bldgarea", "bldgclass"]:
        raise ValueError("This export is for the student's confirmed three-input boosting model.")
    development = development_rows(load_table(table_path))
    grid = [{f"model__{key}": [value] for key, value in p.items()} for p in config["parameters"]]
    search = GridSearchCV(estimator(config), grid, cv=chronological_folds(development, range(2, 7)),
                          scoring="neg_brier_score", error_score="raise")
    importance_folds = []
    with threadpool_limits(limits=1):
        search.fit(development[columns], development.label)
        for recorded, (train, test) in zip(result["folds"], chronological_folds(development, (4, 5, 6))):
            model = estimator(config).set_params(**recorded["best_parameters"])
            model.fit(development.iloc[train][columns], development.iloc[train].label)
            importance = permutation_importance(model, development.iloc[test][columns], development.iloc[test].label,
                                                scoring="neg_brier_score", random_state=42, n_repeats=5)
            importance_folds.append({"month": recorded["month"], "importance_mean": dict(zip(columns, importance.importances_mean.tolist()))})
    model_version = "a4-boosting-size-type"
    metadata = {"model_version": model_version, "selected_config": candidate, "feature_order": columns,
                "training_date_start": str(development.sale_date.min().date()),
                "training_date_end": str(development.sale_date.max().date()), "training_rows": len(development),
                "pluto_version": "24v2", "positive_label": 1, "decision_threshold": 0.5,
                "training_table_sha256": table_hash, "scikit_learn_version": sklearn.__version__,
                "best_parameters": search.best_params_, "development_brier": result["mean_brier"],
                "evaluation_status": "development_only; prior holdout already used by original forest"}
    example = json.loads((data_dir / "example-input.json").read_text())
    rebuilt = build_features(example["lot"], date.fromisoformat(example["sale_date"]))
    if rebuilt != example["features"]:
        raise ValueError("The shared feature builder must reproduce the source example.")
    example["features"] = {column: rebuilt[column] for column in columns}
    sample = pd.DataFrame([example["features"]], columns=columns)
    reference_sample = development.sample(n=min(100, len(development)), random_state=42)
    reference_rows = reference_sample[columns].astype(object).where(pd.notna(reference_sample[columns]), None)
    with handoff_directory(output) as target:
        joblib.dump(search.best_estimator_, target / "model.joblib", compress=3)
        saved = joblib.load(target / "model.joblib")
        probability = float(saved.predict_proba(sample)[0, list(saved.classes_).index(1)])
        example["prediction"] = {"probability_above_median": probability, "class": int(probability >= 0.5)}
        reference = {"model_version": model_version, "training_table_sha256": table_hash,
                     "seed": 42, "sample_size": len(reference_sample), "feature_order": columns,
                     "source_date_start": metadata["training_date_start"], "source_date_end": metadata["training_date_end"],
                     "sample_dates": reference_sample.sale_date.dt.strftime("%Y-%m-%d").tolist(),
                     "rows": reference_rows.to_dict(orient="records")}
        explanation = explain_prediction(saved, sample, reference_rows)
        explanation.update({"model_version": model_version, "bbl": example["bbl"], "sale_date": example["sale_date"]})
        evaluation = {"model_version": model_version, "candidate": candidate, "development_brier": result["mean_brier"],
                      "evaluation_method": "nested chronological April–June outer folds", "development_result": str(study / f"{candidate}.json"),
                      "holdout_status": "not_scored; July–December was already evaluated for the original forest",
                      "holdout_brier": None, "historical_holdout": "artifacts/a4/holdout.json",
                      "historical_holdout_model": "a4-02-forest", "development_importance_folds": importance_folds,
                      "development_permutation_importance": {column: sum(f["importance_mean"][column] for f in importance_folds) / len(importance_folds) for column in columns}}
        for name, value in (("config.json", config), ("metadata.json", metadata), ("example.json", example),
                            ("shap-background.json", reference), ("explanation.json", explanation), ("evaluation.json", evaluation)):
            write_json(target / name, value)
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, default=Path("experiments/expanded"))
    parser.add_argument("--data-dir", type=Path, default=Path("data/processed"))
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    result = export_selected(args.study, args.data_dir, args.out_dir)
    print(f"Saved {result['model_version']} to {args.out_dir}; development Brier {result['development_brier']:.6f}; holdout not rescored.")


if __name__ == "__main__":
    main()
