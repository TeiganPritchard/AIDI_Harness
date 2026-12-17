"""Run one saved A4 experiment on the development period."""

import argparse
import json
from hashlib import file_digest
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import ExtraTreesClassifier, GradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier
from threadpoolctl import threadpool_limits

from .build_training import HOLDOUT_START
from .features import CATEGORICAL_FEATURES, FEATURE_NAMES


SEED = 42
VALIDATION_MONTHS = (4, 5, 6)
DEFAULT_DATA_DIR = Path("data/processed")


def load_table(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype={"bbl": str, "zipcode": str, "bldgclass": str}, parse_dates=["sale_date"])


def development_rows(table: pd.DataFrame) -> pd.DataFrame:
    dates = table["sale_date"]
    return table.loc[(dates >= "2025-01-01") & (dates < pd.Timestamp(HOLDOUT_START))].reset_index(drop=True)


def development_folds(development: pd.DataFrame) -> list[tuple[np.ndarray, np.ndarray]]:
    dates = development["sale_date"]
    if dates.empty or not ((dates >= "2025-01-01") & (dates < pd.Timestamp(HOLDOUT_START))).all():
        raise ValueError("Validation requires January–June 2025 rows only.")
    months = dates.dt.month
    folds = []
    for month in VALIDATION_MONTHS:
        train = np.flatnonzero(months < month)
        validate = np.flatnonzero(months == month)
        if any(development.iloc[indices]["label"].nunique() != 2 for indices in (train, validate)):
            raise ValueError(f"Both labels are required in the train and validation sets for month {month}.")
        folds.append((train, validate))
    return folds


def feature_names(config: dict) -> list[str]:
    if "features" in config:
        selected = config["features"]
        if not selected or len(set(selected)) != len(selected) or any(name not in FEATURE_NAMES for name in selected):
            raise ValueError("features must be a nonempty, unique subset of the source features.")
        if config.get("drop_feature") is not None:
            raise ValueError("Use either features or drop_feature, not both.")
        return [name for name in FEATURE_NAMES if name in selected]
    dropped = config.get("drop_feature")
    if dropped is not None and dropped not in FEATURE_NAMES:
        raise ValueError(f"Unrecognized feature to drop: {dropped}")
    return [name for name in FEATURE_NAMES if name != dropped]


def estimator(config: dict):
    family = config["model"]
    if family == "prior":
        return DummyClassifier(strategy="prior")

    if family == "logistic":
        model = LogisticRegression(max_iter=1000, random_state=SEED)
    elif family == "forest":
        model = RandomForestClassifier(n_estimators=160, random_state=SEED, n_jobs=1)
    elif family == "extra_trees":
        model = ExtraTreesClassifier(n_estimators=160, random_state=SEED, n_jobs=1)
    elif family == "tree":
        model = DecisionTreeClassifier(random_state=SEED)
    elif family == "boosting":
        model = GradientBoostingClassifier(random_state=SEED)
    else:
        raise ValueError(f"Unknown model family: {family}")

    features = feature_names(config)
    categories = [name for name in features if name in CATEGORICAL_FEATURES]
    numeric = [name for name in features if name not in categories]
    numeric_steps = [("impute", SimpleImputer(strategy="median"))]
    if family == "logistic":
        numeric_steps.append(("scale", StandardScaler()))

    transformations = [("categories", OneHotEncoder(handle_unknown="ignore"), categories)]
    if config.get("log_lotarea"):
        if "lotarea" not in numeric or family != "logistic":
            raise ValueError("The log-lot-area comparison requires logistic regression and the lotarea feature.")
        numeric.remove("lotarea")
        log_steps = [numeric_steps[0], ("log", FunctionTransformer(np.log1p)), *numeric_steps[1:]]
        transformations.append(("log_area", Pipeline(log_steps), ["lotarea"]))
    transformations.append(("numeric", Pipeline(numeric_steps), numeric))
    return Pipeline([("features", ColumnTransformer(transformations)), ("model", model)])


def training_table_sha256(path: Path) -> str:
    with path.open("rb") as file:
        return file_digest(file, "sha256").hexdigest()


def run(config: dict, training_csv: Path) -> dict:
    development = development_rows(load_table(training_csv))
    folds = development_folds(development)
    features = feature_names(config)
    grid = {f"model__{key}": values for key, values in config["grid"].items()}
    search = GridSearchCV(estimator(config), grid, scoring="neg_brier_score", cv=folds, refit=False, error_score="raise")
    with threadpool_limits(limits=1):
        search.fit(development[features], development["label"])

    scores = search.cv_results_
    best = search.best_index_
    return {
        "config": config,
        "training_table_sha256": training_table_sha256(training_csv),
        "features": features,
        "scoring": "brier_score",
        "mean_brier": float(-search.best_score_),
        "std_brier": float(scores["std_test_score"][best]),
        "best_parameters": search.best_params_,
        "folds": [
            {
                "validation_month": f"2025-{month:02d}",
                "train_rows": len(train),
                "validation_rows": len(validate),
                "brier": float(-scores[f"split{index}_test_score"][best]),
            }
            for index, (month, (train, validate)) in enumerate(zip(VALIDATION_MONTHS, folds))
        ],
        "grid_results": [
            {"parameters": params, "mean_brier": float(-score)}
            for params, score in zip(scores["params"], scores["mean_test_score"])
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--output", type=Path, help="Defaults to results.json alongside the config")
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8"))
    result = run(config, args.data_dir / "training.csv")
    output = args.output or args.config.with_name("results.json")
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"{config['name']}: mean development Brier {result['mean_brier']:.6f} (lower is better)")
    print(f"Saved {output}")


if __name__ == "__main__":
    main()
