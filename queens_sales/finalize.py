"""Lock the selected A4 model, score the holdout once, and save the A5 handoff."""

import argparse
import json
from contextlib import contextmanager
from datetime import date
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.base import clone
from sklearn.inspection import permutation_importance
from sklearn.metrics import brier_score_loss
from threadpoolctl import threadpool_limits

from .build_training import HOLDOUT_START
from .experiments import DEFAULT_DATA_DIR, SEED, development_folds, development_rows, estimator, feature_names, load_table, training_table_sha256
from .features import build_features


DEFAULT_ARTIFACT_DIR = Path("artifacts/a4")
SHIFT_FEATURES = ("lotarea", "bldgarea", "building_age")


def development_importance(model, development: pd.DataFrame, features: list[str]) -> dict[str, float]:
    inputs, labels = development[features], development["label"]
    importances = []
    for train, validate in development_folds(development):
        fitted = clone(model).fit(inputs.iloc[train], labels.iloc[train])
        result = permutation_importance(
            fitted,
            inputs.iloc[validate],
            labels.iloc[validate],
            scoring="neg_brier_score",
            n_repeats=5,
            random_state=SEED,
        )
        importances.append(result.importances_mean)
    means = np.mean(importances, axis=0)
    return {feature: float(value) for feature, value in sorted(zip(features, means), key=lambda item: -item[1])}


def population_stability_index(development: pd.Series, holdout: pd.Series) -> float:
    cuts = np.unique(development.dropna().quantile([0.2, 0.4, 0.6, 0.8]).dropna().to_numpy())

    def proportions(series: pd.Series) -> np.ndarray:
        bins = np.searchsorted(cuts, series.dropna().to_numpy(), side="right")
        counts = np.append(np.bincount(bins, minlength=len(cuts) + 1), series.isna().sum())
        smoothed = counts + 0.5
        return smoothed / smoothed.sum()

    expected, observed = proportions(development), proportions(holdout)
    return float(np.sum((observed - expected) * np.log(observed / expected)))


def write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


@contextmanager
def handoff_directory(output_dir: Path):
    """Build one handoff at a time beside its destination, with inherited permissions."""
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    pending = output_dir.with_name(f".{output_dir.name}-pending")
    pending.mkdir()
    try:
        if output_dir.exists():
            raise FileExistsError(f"{output_dir} already contains a completed handoff.")
        yield pending
        pending.rename(output_dir)
    except BaseException:
        for artifact in pending.iterdir():
            artifact.unlink()
        pending.rmdir()
        raise


def finalize(config_path: Path, data_dir: Path, output_dir: Path, threshold: float = 0.5) -> dict:
    if output_dir.exists():
        raise FileExistsError(f"{output_dir} already exists. Use the saved holdout result for this A4 run.")
    if not 0 <= threshold <= 1:
        raise ValueError("The class threshold must be a probability between zero and one.")
    config = json.loads(config_path.read_text(encoding="utf-8"))
    result = json.loads(config_path.with_name("results.json").read_text(encoding="utf-8"))
    table_path = data_dir / "training.csv"
    table_hash = training_table_sha256(table_path)
    if result["config"] != config or result["training_table_sha256"] != table_hash:
        raise ValueError("The saved development result must match the chosen config and training table.")

    table = load_table(table_path)
    development = development_rows(table)
    features = feature_names(config)
    model = estimator(config).set_params(**result["best_parameters"])
    with threadpool_limits(limits=1):
        importance = development_importance(model, development, features)
        model.fit(development[features], development["label"])

    metadata = {
        "model_version": f"a4-{config['name']}",
        "selected_config": config["name"],
        "training_date_start": development["sale_date"].min().date().isoformat(),
        "training_date_end": development["sale_date"].max().date().isoformat(),
        "pluto_version": "24v2",
        "feature_order": features,
        "positive_label": 1,
        "decision_threshold": threshold,
        "training_table_sha256": table_hash,
        "scikit_learn_version": sklearn.__version__,
    }
    example = json.loads((data_dir / "example-input.json").read_text(encoding="utf-8"))
    rebuilt = build_features(example["lot"], date.fromisoformat(example["sale_date"]))
    if rebuilt != example["features"]:
        raise ValueError("The shared feature module does not reproduce the training example.")
    example["features"] = {name: rebuilt[name] for name in features}
    sample = pd.DataFrame([example["features"]], columns=features)

    with handoff_directory(output_dir) as handoff:
        joblib.dump(model, handoff / "model.joblib", compress=3)
        saved_model = joblib.load(handoff / "model.joblib")
        positive_column = list(saved_model.classes_).index(1)
        probability = float(saved_model.predict_proba(sample)[0, positive_column])
        example["prediction"] = {"probability_above_median": probability, "class": int(probability >= threshold)}
        write_json(handoff / "metadata.json", metadata)
        write_json(handoff / "example.json", example)

        holdout = table.loc[(table["sale_date"] >= pd.Timestamp(HOLDOUT_START)) & (table["sale_date"] < "2026-01-01")]
        predictions = saved_model.predict_proba(holdout[features])[:, positive_column]
        final_result = {
            "selected_config": config["name"],
            "development_brier": result["mean_brier"],
            "holdout_brier": float(brier_score_loss(holdout["label"], predictions)),
            "development_rows": len(development),
            "development_positive_share": float(development["label"].mean()),
            "holdout_rows": len(holdout),
            "holdout_positive_share": float(holdout["label"].mean()),
            "feature_psi": {name: population_stability_index(development[name], holdout[name]) for name in SHIFT_FEATURES},
            "development_permutation_importance": importance,
        }
        write_json(handoff / "holdout.json", final_result)
    return final_result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path, help="Config for the model chosen using development results")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_ARTIFACT_DIR)
    parser.add_argument("--threshold", type=float, default=0.5)
    args = parser.parse_args()
    result = finalize(args.config, args.data_dir, args.out_dir, args.threshold)
    print(f"{result['selected_config']}: final holdout Brier {result['holdout_brier']:.6f}")
    print(f"Saved the A5 handoff to {args.out_dir}")


if __name__ == "__main__":
    main()
