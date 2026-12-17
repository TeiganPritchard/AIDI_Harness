FROM python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    MPLCONFIGDIR=/tmp/matplotlib \
    OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1 \
    QUEENS_A5_DATA_DIR=/data \
    QUEENS_A5_ARTIFACT_DIR=/app/artifacts/a4-boosting

WORKDIR /app

# OpenMP runtime for the pinned scientific Python wheels.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY Assignment2.py ./
COPY queens_sales/ ./queens_sales/
COPY artifacts/a4-boosting/model.joblib \
     artifacts/a4-boosting/metadata.json \
     artifacts/a4-boosting/example.json \
     artifacts/a4-boosting/shap-background.json \
     artifacts/a4-boosting/explanation.json \
     ./artifacts/a4-boosting/

RUN mkdir -p /data
USER 10001:10001
EXPOSE 8000

CMD ["python", "-m", "uvicorn", "Assignment2:app", "--host", "0.0.0.0", "--port", "8000"]
