"""A2's addition service extended with A5 model inference.

Original /add: TeiganPritchard/AIDI_Assignments, commit
5000d685427848f2c68b6157e010d07c83acba02, Assignment2.py.
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError

from queens_sales.api import prediction_lifespan, prediction_router, validation_error


def create_app(data_dir: Path | None = None, artifact_dir: Path | None = None) -> FastAPI:
    application = FastAPI(title="Queens home-sales model", lifespan=prediction_lifespan(data_dir, artifact_dir))

    @application.post("/add")
    def add(num1: int, num2: int):
        return {"sum": num1 + num2}

    application.add_exception_handler(RequestValidationError, validation_error)
    application.include_router(prediction_router)
    return application


app = create_app()
