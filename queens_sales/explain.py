"""Explain a forest or binary gradient booster using development-only references."""

import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import shap
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier

from .experiments import SEED, development_rows, load_table, training_table_sha256


LABELS = {
    "lotarea": "Lot area",
    "bldgarea": "Building floor area",
    "unitsres": "Residential units",
    "building_age": "Building age",
    "zipcode": "ZIP code",
    "bldgclass": "Building class",
}


def dense(values):
    return values.toarray() if hasattr(values, "toarray") else np.asarray(values)


def explain_prediction(pipeline, inputs, background, positive_label=1):
    """Group encoded Tree SHAP values back to the original property fields."""
    if len(inputs) != 1 or background.empty:
        raise ValueError("Explain one home at a time with a nonempty reference sample.")
    preprocessor = pipeline.named_steps["features"]
    forest = pipeline.named_steps["model"]
    if not isinstance(forest, (RandomForestClassifier, GradientBoostingClassifier)):
        raise ValueError("This explanation implementation requires a random forest or binary gradient booster.")
    if isinstance(forest, GradientBoostingClassifier) and len(forest.classes_) != 2:
        raise ValueError("Gradient-boosting explanations require binary labels.")
    columns = list(preprocessor.feature_names_in_)
    encoded_background = dense(preprocessor.transform(background[columns]))
    encoded_inputs = dense(preprocessor.transform(inputs[columns]))
    explainer = shap.TreeExplainer(
        forest, data=encoded_background, model_output="probability",
        feature_perturbation="interventional",
    )
    explanation = explainer(encoded_inputs)
    positive_column = list(forest.classes_).index(positive_label)
    if isinstance(forest, GradientBoostingClassifier):
        # Binary boosting exposes one SHAP output, for classes_[1].
        values = explanation.values[0]
        base = float(explanation.base_values[0])
        if positive_column == 0:
            values = -values
            base = 1 - base
    else:
        values = explanation.values[0, :, positive_column]
        base = float(explanation.base_values[0, positive_column])
    grouped = {name: 0.0 for name in columns}
    for name, transformer, original_columns in preprocessor.transformers_:
        if name == "remainder":
            continue
        output = preprocessor.output_indices_[name]
        block = values[output]
        if name == "categories":
            if transformer.drop is not None or transformer.min_frequency is not None or transformer.max_categories is not None:
                raise ValueError("Category grouping expects the A4 encoder without dropped or grouped levels.")
            offset = 0
            for column, levels in zip(original_columns, transformer.categories_):
                grouped[column] += float(block[offset:offset + len(levels)].sum())
                offset += len(levels)
            if offset != len(block):
                raise ValueError("Encoded category contributions could not be grouped.")
        else:
            if len(original_columns) != len(block):
                raise ValueError("Numeric contribution count differs from the input fields.")
            for column, value in zip(original_columns, block):
                grouped[column] += float(value)
    probability = float(pipeline.predict_proba(inputs[columns])[0, positive_column])
    reconstructed = base + sum(grouped.values())
    if not np.isclose(reconstructed, probability, atol=1e-6, rtol=0):
        raise ValueError("SHAP contributions did not reconstruct the predicted probability.")
    return {
        "method": "Tree SHAP, interventional, probability output",
        "reference_probability": base,
        "probability_above_median": probability,
        "reconstructed_probability": reconstructed,
        "factors": [
            {
                "feature": name, "label": LABELS[name],
                "contribution_percentage_points": value * 100,
                "direction": "up" if value > 0 else "down" if value < 0 else "neutral",
            }
            for name, value in sorted(grouped.items(), key=lambda item: -abs(item[1]))
        ],
        "interpretation": "These factors explain the model's probability relative to its reference sample; they do not establish changes in sale price or causal effects.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("data/processed"))
    parser.add_argument("--artifact-dir", type=Path, default=Path("artifacts/a4-boosting"))
    args = parser.parse_args()
    metadata = json.loads((args.artifact_dir / "metadata.json").read_text())
    table = args.data_dir / "training.csv"
    if training_table_sha256(table) != metadata["training_table_sha256"]:
        raise ValueError("The reference table must match the saved model's training table.")
    development = development_rows(load_table(table))
    sample = development.sample(n=min(100, len(development)), random_state=SEED)
    columns = metadata["feature_order"]
    background = sample[columns].astype(object).where(pd.notna(sample[columns]), None)
    reference = {
        "model_version": metadata["model_version"],
        "training_table_sha256": metadata["training_table_sha256"],
        "seed": SEED, "sample_size": len(sample),
        "source_date_start": development["sale_date"].min().date().isoformat(),
        "source_date_end": development["sale_date"].max().date().isoformat(),
        "sample_dates": sample["sale_date"].dt.strftime("%Y-%m-%d").tolist(),
        "feature_order": columns, "rows": background.to_dict(orient="records"),
    }
    model = joblib.load(args.artifact_dir / "model.joblib")
    example = json.loads((args.artifact_dir / "example.json").read_text())
    result = explain_prediction(model, pd.DataFrame([example["features"]]), background, metadata["positive_label"])
    result.update({"model_version": metadata["model_version"], "bbl": example["bbl"], "sale_date": example["sale_date"], "shap_version": shap.__version__})
    for name, payload in (("shap-background.json", reference), ("explanation.json", result)):
        (args.artifact_dir / name).write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Saved {len(sample)} development reference rows and an explanation; probability {result['probability_above_median']:.6f}.")


if __name__ == "__main__":
    main()
