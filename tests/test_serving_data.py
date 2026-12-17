import csv
import json
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile

import joblib
import pandas as pd

from queens_sales.addressing import parse_address
from queens_sales.explain import explain_prediction
from queens_sales.import_pluto import SOURCE_FIELDS, checksum, import_pluto
from queens_sales.serving_data import AddressNotFound, AmbiguousAddress, LotStore


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/pluto_serving.csv"


class ServingDataTests(TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.output = self.root / "serving"
        with FIXTURE.open(newline="", encoding="utf-8") as source:
            self.fixture_rows = list(csv.DictReader(source))

    def write_source(self, rows, path=None):
        path = path or self.root / "source.csv"
        with path.open("w", newline="", encoding="utf-8") as target:
            writer = csv.DictWriter(target, fieldnames=SOURCE_FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        return path

    def test_rejection_and_repeated_import_are_deterministic(self):
        first = import_pluto(FIXTURE, self.output)
        first_files = {name: (self.output / name).read_bytes() for name in ("lots.csv", "rejects.csv", "manifest.json")}
        second = import_pluto(FIXTURE, self.output)
        self.assertEqual(first, second)
        self.assertEqual(first_files, {name: (self.output / name).read_bytes() for name in first_files})
        self.assertEqual(first["clean_rows"], 4)
        self.assertEqual(first["rejected_rows"], 1)
        self.assertEqual(first["identical_duplicates"], 1)
        store = LotStore(self.output)
        self.assertNotIn("4000000004", store.by_bbl)
        with (self.output / "rejects.csv").open(newline="", encoding="utf-8") as source:
            rejected = list(csv.DictReader(source))
        self.assertEqual(rejected[0]["bbl"], "4000000004")
        self.assertIn("lotarea", rejected[0]["reason"])
        self.assertIn("nonnegative", rejected[0]["reason"])

    def test_conflicting_duplicates_remove_all_versions_and_order_does_not_choose_a_winner(self):
        first = self.fixture_rows[1]
        conflict = {**first, "bldgarea": "9999"}
        for rows in ([first, conflict], [conflict, first]):
            result = import_pluto(self.write_source([self.fixture_rows[0], *rows]), self.output)
            self.assertEqual(result["conflicting_bbls"], 1)
            self.assertEqual(result["rejected_rows"], 2)
            self.assertNotIn(first["bbl"], LotStore(self.output).by_bbl)

    def test_invalid_fields_are_rejected_instead_of_reaching_the_imputer(self):
        invalid = [{**self.fixture_rows[0], field: value} for field, value in (
            ("bbl", "4009490034.5"), ("bbl", "bad"), ("zipcode", "00000"),
            ("lotarea", "nan"), ("bldgarea", "infinity"), ("bldgarea", "nonsense"),
            ("yearbuilt", "1950.5"), ("bldgclass", ""), ("version", "24v3"), ("borough", "UNKNOWN"),
        )]
        result = import_pluto(self.write_source([self.fixture_rows[0], *invalid]), self.output)
        self.assertEqual(result["clean_rows"], 1)
        self.assertEqual(result["rejected_rows"], len(invalid))

    def test_empty_numeric_values_stay_missing_and_zero_stays_zero(self):
        row = {**self.fixture_rows[0], "lotarea": "", "bldgarea": "0", "unitsres": "", "yearbuilt": "0"}
        import_pluto(self.write_source([row]), self.output)
        features = LotStore(self.output).features_for("19-48 81 STREET", date(2025, 4, 14), ["lotarea", "bldgarea", "building_age"])
        self.assertEqual(features, {"lotarea": None, "bldgarea": 0.0, "building_age": None})

    def test_lookup_returns_zero_one_or_many_distinct_lots_and_preserves_hyphens(self):
        import_pluto(FIXTURE, self.output)
        store = LotStore(self.output)
        self.assertEqual(store.resolve(" 19-48   81 st., Queens, NY 11370 ")["bbl"], "4009490034")
        self.assertEqual(len(store.find("10-10 FIXTURE ST")), 3)
        with self.assertRaises(AmbiguousAddress) as error:
            store.resolve("10-10 FIXTURE STREET", "11370")
        self.assertEqual(error.exception.bbls, ["4000000001", "4000000002"])
        self.assertEqual(store.resolve("10-10 FIXTURE STREET", "11371")["bbl"], "4000000003")
        with self.assertRaises(AddressNotFound):
            store.resolve("1948 81 STREET")
        with self.assertRaises(AddressNotFound):
            store.resolve("99-99 MISSING STREET")
        with self.assertRaises(ValueError):
            parse_address("19-48 81 STREET, Queens, NY 11370", "11371")
        with self.assertRaises(ValueError):
            parse_address("19-48 81 STREET, Brooklyn, NY 11370")

    def test_malformed_csv_row_is_logged_and_broken_header_preserves_previous_outputs(self):
        source = self.write_source([self.fixture_rows[0]])
        with source.open("a", encoding="utf-8") as target:
            target.write("4000000004,QN,BAD ROW,11370,2000,1000,1,1950,A1,24v2,EXTRA\n")
        self.assertEqual(import_pluto(source, self.output)["rejected_rows"], 1)
        previous = (self.output / "lots.csv").read_bytes()
        source.write_text("bbl,address\n4000000004,BAD ROW\n")
        with self.assertRaises(ValueError):
            import_pluto(source, self.output)
        self.assertEqual((self.output / "lots.csv").read_bytes(), previous)
        LotStore(self.output)
        source = self.write_source([self.fixture_rows[4]])
        with self.assertRaises(ValueError):
            import_pluto(source, self.output)
        self.assertEqual((self.output / "lots.csv").read_bytes(), previous)

    def test_changed_clean_bytes_or_version_are_not_silently_served(self):
        import_pluto(FIXTURE, self.output)
        with self.assertRaises(ValueError):
            LotStore(self.output, expected_pluto_version="25v1")
        clean = self.output / "lots.csv"
        clean.write_bytes(clean.read_bytes().replace(b"1800", b"9999"))
        with self.assertRaisesRegex(ValueError, "checksum"):
            LotStore(self.output)

    def test_duplicate_key_in_rehashed_clean_csv_is_still_rejected(self):
        import_pluto(FIXTURE, self.output)
        clean = self.output / "lots.csv"
        with clean.open("a", encoding="utf-8") as target:
            target.write(clean.read_text().splitlines()[1] + "\n")
        manifest_path = self.output / "manifest.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["lots_sha256"] = checksum(clean)
        manifest_path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "duplicate BBL"):
            LotStore(self.output)

    def test_saved_a4_example_parity_from_imported_address_to_model_and_shap(self):
        source = self.write_source(self.fixture_rows)
        import_pluto(source, self.output)
        # Only clean data and its manifest are needed by inference, not raw data or reject records.
        source.unlink()
        (self.output / "rejects.csv").unlink()
        store = LotStore(self.output)
        artifact = ROOT / "artifacts/a4-boosting"
        metadata = json.loads((artifact / "metadata.json").read_text())
        example = json.loads((artifact / "example.json").read_text())
        features = store.features_for("19-48 81 STREET, Queens, NY 11370", date.fromisoformat(example["sale_date"]), metadata["feature_order"])
        self.assertEqual(features, example["features"])
        self.assertEqual(list(features), metadata["feature_order"])
        self.assertEqual(store.resolve("19-48 81 STREET, Queens, NY 11370")["bbl"], example["bbl"])
        model = joblib.load(artifact / "model.joblib")
        inputs = pd.DataFrame([features], columns=metadata["feature_order"])
        probability = model.predict_proba(inputs)[0, list(model.classes_).index(metadata["positive_label"])]
        self.assertAlmostEqual(probability, example["prediction"]["probability_above_median"], delta=1e-12)
        self.assertEqual(int(probability >= metadata["decision_threshold"]), example["prediction"]["class"])
        reference = json.loads((artifact / "shap-background.json").read_text())
        explanation = explain_prediction(model, inputs, pd.DataFrame(reference["rows"]))
        self.assertAlmostEqual(explanation["reconstructed_probability"], probability, delta=1e-6)
