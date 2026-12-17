"""Try the saved A4 classifier locally using a PLUTO lot and proposed sale date."""

import argparse
import json
import re
from datetime import date
from pathlib import Path

import joblib
import pandas as pd

from .build_training import lots_from_pluto
from .features import build_features
from .explain import explain_prediction


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bbl", help="10-digit Queens borough, block and lot ID. Defaults to the saved example.")
    parser.add_argument("--date", type=date.fromisoformat, help="Proposed sale date as YYYY-MM-DD")
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw"), help="Folder with the archived PLUTO ZIP")
    parser.add_argument("--artifact-dir", type=Path, default=Path("artifacts/a4-boosting"), help="Folder with the fitted A4 model")
    args = parser.parse_args()

    metadata = json.loads((args.artifact_dir / "metadata.json").read_text(encoding="utf-8"))
    example = json.loads((args.artifact_dir / "example.json").read_text(encoding="utf-8"))
    bbl = args.bbl or example["bbl"]
    sale_date = args.date or date.fromisoformat(example["sale_date"])
    if args.bbl:
        if not re.fullmatch(r"4[0-9]{9}", bbl):
            parser.error("a Queens BBL has 10 digits and starts with 4")
        archive = args.raw_dir / "nyc_pluto_24v2_csv.zip"
        if not archive.is_file():
            parser.error(f"place the PLUTO archive at {archive} or pass its folder with --raw-dir")
        lot = lots_from_pluto(archive, {bbl}).get(bbl)
        if lot is None:
            parser.error(f"no PLUTO 24v2 lot with a valid ZIP matched {bbl}")
    else:
        lot = example["lot"]

    features = build_features(lot, sale_date)
    columns = metadata["feature_order"]
    inputs = pd.DataFrame([features], columns=columns)
    model = joblib.load(args.artifact_dir / "model.joblib")
    positive_column = list(model.classes_).index(metadata["positive_label"])
    probability = float(model.predict_proba(inputs)[0, positive_column])
    cutoff = metadata["decision_threshold"]
    prediction = "above median" if probability >= cutoff else "at or below median"

    print(f"{lot['address']} | Queens {lot['zipcode']} | BBL {bbl}")
    print(f"Proposed sale date: {sale_date.isoformat()}")
    print(f"Estimated chance of selling above the recent ZIP median: {probability:.2%}")
    print(f"Class: {prediction} ({cutoff:.0%} cutoff)")
    print(f"Model: {metadata['model_version']} | PLUTO: {metadata['pluto_version']}")
    print("Model inputs:")
    for name in columns:
        print(f"  {name}: {features[name]}")

    reference = json.loads((args.artifact_dir / "shap-background.json").read_text(encoding="utf-8"))
    if reference["model_version"] != metadata["model_version"] or reference["training_table_sha256"] != metadata["training_table_sha256"]:
        raise ValueError("The explanation reference must match the saved model.")
    explanation = explain_prediction(model, inputs, pd.DataFrame(reference["rows"], columns=columns), metadata["positive_label"])
    print(f"Reference probability: {explanation['reference_probability']:.2%}")
    print("Factors moving this home's estimated chance up or down:")
    for factor in explanation["factors"]:
        print(f"  {factor['label']}: {factor['contribution_percentage_points']:+.2f} percentage points")
    print("These factors explain the model's estimate; they do not establish changes in sale price.")


if __name__ == "__main__":
    main()
