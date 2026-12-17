import json
import shutil
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from Assignment2 import create_app
from queens_sales.import_pluto import import_pluto


ROOT = Path(__file__).resolve().parents[1]
GOOD = {"address": "19-48 81 STREET, Queens, NY 11370", "sale_date": "2025-04-14"}
INVALID = {"detail": {"code": "invalid_request", "message": "Use a nonempty address and a valid sale_date in YYYY-MM-DD format."}}
EXPECTED = {
    "probability_above_median": 0.183583, "class": 0, "bbl": "4009490034",
    "model_version": "a4-boosting-size-type", "pluto_version": "24v2",
    "explanation": {"reference_probability": 0.515351, "factors": [
        {"feature": "lotarea", "contribution_percentage_points": -13.675874},
        {"feature": "bldgarea", "contribution_percentage_points": -11.875039},
        {"feature": "bldgclass", "contribution_percentage_points": -7.625826},
    ]},
}


class EndpointTests(TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.data = Path(self.temporary.name) / "serving"
        import_pluto(ROOT / "tests/fixtures/pluto_serving.csv", self.data)
        self.app = create_app(self.data, ROOT / "artifacts/a4-boosting")
        self.client = TestClient(self.app)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def test_good_request_exact_response_and_internal_feature_probability_parity(self):
        service = self.app.state.predictor
        original = service.store.features_for
        captured = []
        probabilities = []
        original_predict = service.model.predict_proba
        def capture(address, sale_date, columns):
            result = original(address, sale_date, columns)
            captured.append((sale_date, result))
            return result
        def capture_probability(inputs):
            result = original_predict(inputs)
            probabilities.append(float(result[0, service.positive_column]))
            return result
        with patch.object(service.store, "features_for", side_effect=capture), \
             patch.object(service.model, "predict_proba", side_effect=capture_probability):
            response = self.client.post("/predict", json=GOOD)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), EXPECTED)
        example = json.loads((ROOT / "artifacts/a4-boosting/example.json").read_text())
        self.assertEqual(captured, [(date(2025, 4, 14), example["features"])])
        self.assertEqual(list(captured[0][1]), service.metadata["feature_order"])
        self.assertTrue(probabilities)
        for probability in probabilities:
            self.assertAlmostEqual(probability, example["prediction"]["probability_above_median"], delta=1e-12)

    def test_add_keeps_its_original_query_parameter_contract(self):
        for first, second, total in ((2, 3, 5), (-4, 7, 3), (0, 0, 0)):
            with self.subTest(first=first, second=second):
                response = self.client.post("/add", params={"num1": first, "num2": second})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json(), {"sum": total})
        for parameters in ({"num1": "bad", "num2": "3"}, {"num1": 2}):
            self.assertEqual(self.client.post("/add", params=parameters).status_code, 422)

    def test_missing_and_ambiguous_addresses_get_exact_errors_without_predicting(self):
        cases = [
            ("99-99 MISSING STREET", 404, {"detail": {"code": "address_not_found", "message": "No Queens lot matched this address. Check the street address and ZIP."}}),
            ("10-10 FIXTURE STREET, Queens, NY 11370", 409, {"detail": {"code": "ambiguous_address", "message": "Several Queens lots matched this address. Include the ZIP or a more specific street address."}}),
        ]
        with patch.object(self.app.state.predictor.model, "predict_proba", side_effect=AssertionError("Should not predict for a problem address")):
            for address, status, expected in cases:
                response = self.client.post("/predict", json={**GOOD, "address": address})
                self.assertEqual(response.status_code, status)
                self.assertEqual(response.json(), expected)

    def test_invalid_requests_get_stable_422_and_do_not_reach_prediction(self):
        bodies = [{**GOOD, "sale_date": value} for value in (
            "2025-02-30", "2025-2-03", "2025-04-14T00:00:00", "2025-04-14 ", "not-a-date", 1744588800, None,
        )]
        bodies += [{"address": GOOD["address"]}, {"sale_date": GOOD["sale_date"]},
                   {**GOOD, "address": "  "}, {**GOOD, "address": 123},
                   {**GOOD, "address": "19-48 81 STREET, Brooklyn, NY 11370"},
                   {**GOOD, "address": "A" * 301}, {**GOOD, "unknown": "field"}, [], None]
        with patch.object(self.app.state.predictor, "predict", side_effect=AssertionError("Validation must happen first")):
            for body in bodies:
                with self.subTest(body=body):
                    response = self.client.post("/predict", json=body)
                    self.assertEqual(response.status_code, 422)
                    self.assertEqual(response.json(), INVALID)
            response = self.client.post("/predict", content="{", headers={"Content-Type": "application/json"})
            self.assertEqual(response.status_code, 422)
            self.assertEqual(response.json(), INVALID)

    def test_requests_reuse_loaded_assets_and_leave_date_independent_features_unchanged(self):
        with patch("queens_sales.api.joblib.load", side_effect=AssertionError("Model must already be loaded")), \
             patch("queens_sales.api.LotStore", side_effect=AssertionError("Data must already be loaded")):
            first = self.client.post("/predict", json=GOOD)
            later = self.client.post("/predict", json={**GOOD, "sale_date": "2026-04-14"})
        self.assertEqual(first.json(), EXPECTED)
        self.assertEqual(later.json(), EXPECTED)


class UnavailablePredictionTests(TestCase):
    def test_missing_data_does_not_disable_the_a2_addition_route(self):
        with TemporaryDirectory() as temporary:
            app = create_app(Path(temporary) / "missing", ROOT / "artifacts/a4-boosting")
            with self.assertLogs("queens_sales.api", level="ERROR"), TestClient(app) as client:
                self.assertEqual(client.post("/add", params={"num1": 2, "num2": 3}).json(), {"sum": 5})
                response = client.post("/predict", json=GOOD)
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.json()["detail"]["code"], "prediction_unavailable")
                self.assertIn("PLUTO import", response.json()["detail"]["message"])

    def test_wrong_explanation_bundle_cannot_produce_a_prediction(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            artifacts = root / "model"
            artifacts.mkdir()
            for name in ("model.joblib", "metadata.json", "shap-background.json"):
                shutil.copyfile(ROOT / "artifacts/a4-boosting" / name, artifacts / name)
            reference = json.loads((artifacts / "shap-background.json").read_text())
            reference["model_version"] = "wrong-model"
            (artifacts / "shap-background.json").write_text(json.dumps(reference))
            data = root / "data"
            import_pluto(ROOT / "tests/fixtures/pluto_serving.csv", data)
            with self.assertLogs("queens_sales.api", level="ERROR"), TestClient(create_app(data, artifacts)) as client:
                self.assertEqual(client.post("/predict", json=GOOD).status_code, 503)
                self.assertEqual(client.post("/add", params={"num1": 2, "num2": 3}).json(), {"sum": 5})
