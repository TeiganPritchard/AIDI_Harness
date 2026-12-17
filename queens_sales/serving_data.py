"""Read clean serving lots and reuse A4's feature builder after address resolution."""

import csv
import io
import json
from collections import defaultdict
from datetime import date
from hashlib import sha256
from pathlib import Path

from .addressing import parse_address
from .features import FEATURE_NAMES, build_features
from .import_pluto import CLEAN_FIELDS, PLUTO_VERSION, SCHEMA_VERSION, clean_record


class AddressNotFound(LookupError):
    pass


class AmbiguousAddress(LookupError):
    def __init__(self, matches):
        self.bbls = [row["bbl"] for row in matches]
        super().__init__(f"Several lots matched: {', '.join(self.bbls)}")


class LotStore:
    def __init__(self, directory: Path, expected_pluto_version: str = PLUTO_VERSION):
        directory = Path(directory)
        manifest_path = directory / "manifest.json"
        manifest_bytes = manifest_path.read_bytes()
        self.manifest = json.loads(manifest_bytes)
        if self.manifest["schema_version"] != SCHEMA_VERSION or self.manifest["pluto_version"] != expected_pluto_version:
            raise ValueError("Imported schema/PLUTO version does not match the serving contract.")
        if self.manifest["columns"] != list(CLEAN_FIELDS):
            raise ValueError("Imported columns do not match the serving schema.")
        # Verify bytes actually read, rather than hashing one file then reopening another generation.
        clean_bytes = (directory / "lots.csv").read_bytes()
        if sha256(clean_bytes).hexdigest() != self.manifest["lots_sha256"]:
            raise ValueError("Clean data checksum mismatch; rerun the import before serving.")
        self.by_bbl = {}
        self.by_address = defaultdict(list)
        reader = csv.DictReader(io.StringIO(clean_bytes.decode("utf-8"), newline=""))
        if reader.fieldnames != list(CLEAN_FIELDS):
            raise ValueError("Clean CSV header differs from the manifest.")
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError("Malformed clean CSV record.")
            validated = clean_record({**row, "borough": "QN", "version": row["pluto_version"]})
            if row != validated or row["bbl"] in self.by_bbl:
                raise ValueError("Clean data contains a noncanonical record or duplicate BBL.")
            self.by_bbl[row["bbl"]] = row
            self.by_address[row["normalized_address"]].append(row["bbl"])
        if len(self.by_bbl) != self.manifest["clean_rows"]:
            raise ValueError("Clean row count differs from the manifest.")
        if manifest_path.read_bytes() != manifest_bytes:
            raise ValueError("Import changed during loading; retry once the import has completed.")

    def find(self, address: str, zipcode: str | None = None) -> list[dict]:
        normalized, zipcode = parse_address(address, zipcode)
        return [dict(self.by_bbl[bbl]) for bbl in self.by_address.get(normalized, [])
                if zipcode is None or self.by_bbl[bbl]["zipcode"] == zipcode]

    def resolve(self, address: str, zipcode: str | None = None) -> dict:
        matches = self.find(address, zipcode)
        if not matches:
            raise AddressNotFound("No Queens lot matched this address and ZIP.")
        if len(matches) > 1:
            raise AmbiguousAddress(matches)
        return matches[0]

    def features_for(self, address: str, sale_date: date, feature_order: list[str], zipcode: str | None = None) -> dict:
        if type(sale_date) is not date:
            raise ValueError("sale_date must be a parsed calendar date.")
        if not feature_order or len(set(feature_order)) != len(feature_order) or any(name not in FEATURE_NAMES for name in feature_order):
            raise ValueError("Model feature_order must contain unique A4 feature names.")
        row = self.resolve(address, zipcode)
        features = build_features(row, sale_date)
        return {name: features[name] for name in feature_order}


def verify_saved_example(directory: Path, artifact_dir: Path) -> dict:
    """Check the actual clean-data path against the selected A4 example, without raw data."""
    import math
    import joblib
    import pandas as pd
    from .explain import explain_prediction

    artifact_dir = Path(artifact_dir)
    metadata = json.loads((artifact_dir / "metadata.json").read_text())
    example = json.loads((artifact_dir / "example.json").read_text())
    reference = json.loads((artifact_dir / "shap-background.json").read_text())
    if reference["model_version"] != metadata["model_version"] or reference["training_table_sha256"] != metadata["training_table_sha256"]:
        raise ValueError("The explanation reference must match the selected model metadata.")
    store = LotStore(directory, expected_pluto_version=metadata["pluto_version"])
    address = f"{example['lot']['address']}, Queens, NY {example['lot']['zipcode']}"
    row = store.resolve(address)
    if row["bbl"] != example["bbl"]:
        raise ValueError("Imported address resolved to a different lot than the A4 example.")
    features = store.features_for(address, date.fromisoformat(example["sale_date"]), metadata["feature_order"])
    if features != example["features"] or list(features) != metadata["feature_order"]:
        raise ValueError("Imported inference features differ from A4 values or order.")
    inputs = pd.DataFrame([features], columns=metadata["feature_order"])
    model = joblib.load(artifact_dir / "model.joblib")
    probability = float(model.predict_proba(inputs)[0, list(model.classes_).index(metadata["positive_label"])])
    prediction = int(probability >= metadata["decision_threshold"])
    if not math.isclose(probability, example["prediction"]["probability_above_median"], abs_tol=1e-12, rel_tol=0) or prediction != example["prediction"]["class"]:
        raise ValueError("Imported inference does not reproduce A4's saved prediction.")
    explanation = explain_prediction(model, inputs, pd.DataFrame(reference["rows"], columns=metadata["feature_order"]), metadata["positive_label"])
    return {"status": "passed", "model_version": metadata["model_version"], "bbl": row["bbl"],
            "feature_order": metadata["feature_order"], "features": features,
            "probability_above_median": probability, "class": prediction,
            "shap_reconstruction_error": abs(explanation["reconstructed_probability"] - probability),
            "imported_rows": len(store.by_bbl), "import_manifest": store.manifest}


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Verify imported serving data against the saved A4 example.")
    parser.add_argument("--data-dir", type=Path, default=Path("data/serving"))
    parser.add_argument("--artifact-dir", type=Path, default=Path("artifacts/a4-boosting"))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = verify_saved_example(args.data_dir, args.artifact_dir)
    serialized = json.dumps(result, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(serialized, encoding="utf-8")
    print(serialized, end="")


if __name__ == "__main__":
    main()
