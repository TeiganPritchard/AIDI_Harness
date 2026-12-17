"""A5 HTTP contract and a startup-loaded prediction service."""

import json
import logging
import math
import os
import re
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

import joblib
import pandas as pd
from fastapi import APIRouter, HTTPException, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .addressing import parse_address
from .explain import explain_prediction
from .serving_data import AddressNotFound, AmbiguousAddress, LotStore


ROOT = Path(__file__).resolve().parents[1]
INVALID_REQUEST = {"code": "invalid_request", "message": "Use a nonempty address and a valid sale_date in YYYY-MM-DD format."}
UNAVAILABLE = {"code": "prediction_unavailable", "message": "Prediction data or model is unavailable. Run the PLUTO import and check the configured model bundle before restarting the service."}
prediction_router = APIRouter()
logger = logging.getLogger(__name__)


class PredictionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    address: str = Field(strict=True, min_length=1, max_length=300)
    sale_date: date

    @field_validator("address")
    @classmethod
    def supported_address(cls, value):
        value = value.strip()
        parse_address(value)
        return value

    @field_validator("sale_date", mode="before")
    @classmethod
    def exact_iso_date(cls, value):
        if not isinstance(value, str) or re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value) is None:
            raise ValueError("Use a calendar date in YYYY-MM-DD format.")
        return value


class ExplanationFactor(BaseModel):
    feature: str
    contribution_percentage_points: float


class ProbabilityExplanation(BaseModel):
    reference_probability: float = Field(ge=0, le=1)
    factors: list[ExplanationFactor]


class PredictionResponse(BaseModel):
    probability_above_median: float = Field(ge=0, le=1)
    predicted_class: int = Field(alias="class", ge=0, le=1)
    bbl: str
    model_version: str
    pluto_version: str
    explanation: ProbabilityExplanation


class PredictionService:
    def __init__(self, data_dir: Path, artifact_dir: Path):
        self.metadata = json.loads((artifact_dir / "metadata.json").read_text())
        reference = json.loads((artifact_dir / "shap-background.json").read_text())
        self.model = joblib.load(artifact_dir / "model.joblib")
        columns = self.metadata["feature_order"]
        if list(self.model.named_steps["features"].feature_names_in_) != columns:
            raise ValueError("Model feature order differs from its metadata.")
        for key in ("model_version", "training_table_sha256", "feature_order"):
            if reference[key] != self.metadata[key]:
                raise ValueError(f"SHAP reference differs from metadata: {key}")
        self.positive_column = list(self.model.classes_).index(self.metadata["positive_label"])
        threshold = self.metadata["decision_threshold"]
        if not isinstance(threshold, (int, float)) or not math.isfinite(threshold) or not 0 <= threshold <= 1:
            raise ValueError("Invalid model threshold.")
        if any(self.model.get_params()[key] != value for key, value in self.metadata["best_parameters"].items()):
            raise ValueError("Saved model parameters differ from metadata.")
        self.background = pd.DataFrame(reference["rows"], columns=columns)
        if self.background.empty or not all(self.metadata["training_date_start"] <= d <= self.metadata["training_date_end"] for d in reference["sample_dates"]):
            raise ValueError("SHAP reference must contain training-period data.")
        self.store = LotStore(data_dir, expected_pluto_version=self.metadata["pluto_version"])

    def predict(self, payload: PredictionRequest) -> dict:
        columns = self.metadata["feature_order"]
        lot = self.store.resolve(payload.address)
        features = self.store.features_for(payload.address, payload.sale_date, columns)
        inputs = pd.DataFrame([features], columns=columns)
        probability = float(self.model.predict_proba(inputs)[0, self.positive_column])
        explanation = explain_prediction(self.model, inputs, self.background, self.metadata["positive_label"])
        return {"probability_above_median": round(probability, 6),
                "class": int(probability >= self.metadata["decision_threshold"]), "bbl": lot["bbl"],
                "model_version": self.metadata["model_version"], "pluto_version": self.metadata["pluto_version"],
                "explanation": {"reference_probability": round(explanation["reference_probability"], 6),
                                "factors": [{"feature": factor["feature"], "contribution_percentage_points": round(factor["contribution_percentage_points"], 6)}
                                            for factor in explanation["factors"]]}}


def prediction_lifespan(data_dir=None, artifact_dir=None):
    @asynccontextmanager
    async def lifespan(app):
        app.state.predictor = None
        selected_data = Path(data_dir) if data_dir is not None else Path(os.environ.get("QUEENS_A5_DATA_DIR", ROOT / "data/serving"))
        selected_artifacts = Path(artifact_dir) if artifact_dir is not None else Path(os.environ.get("QUEENS_A5_ARTIFACT_DIR", ROOT / "artifacts/a4-boosting"))
        try:
            app.state.predictor = PredictionService(selected_data, selected_artifacts)
        except (OSError, ValueError, KeyError, TypeError):
            logger.exception("Prediction startup failed; /add is available, /predict will return 503.")
        try:
            yield
        finally:
            app.state.predictor = None
    return lifespan


async def validation_error(request, error):
    if request.url.path == "/predict":
        return JSONResponse(status_code=422, content={"detail": INVALID_REQUEST})
    return await request_validation_exception_handler(request, error)


@prediction_router.post("/predict", response_model=PredictionResponse)
def predict(payload: PredictionRequest, request: Request):
    service = getattr(request.app.state, "predictor", None)
    if service is None:
        raise HTTPException(status_code=503, detail=UNAVAILABLE)
    try:
        return service.predict(payload)
    except AddressNotFound as error:
        raise HTTPException(status_code=404, detail={"code": "address_not_found", "message": "No Queens lot matched this address. Check the street address and ZIP."}) from error
    except AmbiguousAddress as error:
        raise HTTPException(status_code=409, detail={"code": "ambiguous_address", "message": "Several Queens lots matched this address. Include the ZIP or a more specific street address."}) from error
