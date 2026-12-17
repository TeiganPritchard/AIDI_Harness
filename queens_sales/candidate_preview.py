"""Preview a development candidate on the saved lot without changing the A5 handoff."""

import argparse
import json
from datetime import date
from hashlib import sha256
from pathlib import Path

import pandas as pd
from sklearn.model_selection import GridSearchCV
from threadpoolctl import threadpool_limits

from .experiments import development_rows, estimator, feature_names, load_table, training_table_sha256
from .explain import explain_prediction
from .exploration import chronological_folds, save_json
from .features import build_features


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, default=Path("experiments/expanded"))
    parser.add_argument("--candidate")
    parser.add_argument("--data", type=Path, default=Path("data/processed/training.csv"))
    args = parser.parse_args()
    selection = json.loads((args.study / "selection.json").read_text())
    candidate = args.candidate or selection["simplicity_recommendation"]
    result = json.loads((args.study / f"{candidate}.json").read_text())
    if result["identity"]["training_table_sha256"] != training_table_sha256(args.data):
        raise ValueError("The development result and preview must use the same table.")
    config = result["config"]
    if config["model"] not in ("forest", "boosting"):
        raise ValueError("The current preview supports forest and boosting probability explanations.")
    development = development_rows(load_table(args.data))
    columns = feature_names(config)
    grid = [{f"model__{key}": [value] for key, value in params.items()} for params in config["parameters"]]
    search = GridSearchCV(estimator(config), grid, scoring="neg_brier_score",
                          cv=chronological_folds(development, range(2, 7)), error_score="raise")
    example = json.loads(Path("artifacts/a4/example.json").read_text())
    features = build_features(example["lot"], date.fromisoformat(example["sale_date"]))
    if any(features[column] != example["features"][column] for column in columns):
        raise ValueError("Shared features differ from the saved example.")
    background = development.sample(n=100, random_state=42)[columns]
    with threadpool_limits(limits=1):
        search.fit(development[columns], development.label)
        explanation = explain_prediction(search.best_estimator_, pd.DataFrame([features])[columns], background)
    source_files = ("candidate_preview.py", "exploration.py", "experiments.py", "features.py", "explain.py")
    output = {
        "candidate": candidate, "status": "development preview only; model selection pending",
        "data_identity": result["identity"],
        "preview_source_sha256": sha256(b"".join(Path(__file__).with_name(name).read_bytes() for name in source_files)).hexdigest(),
        "features": columns, "best_parameters_full_development_search": search.best_params_,
        "full_development_search_brier_not_independent_evaluation": float(-search.best_score_),
        "nested_outer_mean_brier": result["mean_brier"], "reference_rows": len(background),
        "reference_dates": background.index.map(lambda i: str(development.loc[i, "sale_date"].date())).tolist(),
        "bbl": example["bbl"], "sale_date": example["sale_date"],
        "feature_values": {column: features[column] for column in columns},
        "threshold_for_preview": 0.5, "threshold_status": "existing default; no new threshold accepted",
        "class_at_050": int(explanation["probability_above_median"] >= 0.5), "explanation": explanation,
        "saved_handoff_replaced": False, "holdout_scored": False,
    }
    target = args.study / f"preview--{candidate}.json"
    save_json(target, output)
    print(f"{candidate}: {explanation['probability_above_median']:.6f}; SHAP reconstruction verified; saved {target}.")


if __name__ == "__main__":
    main()
