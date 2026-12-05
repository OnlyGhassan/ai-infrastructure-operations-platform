import hashlib
import json
import logging
import os
import time

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from uuid import uuid4

import joblib
import pandas as pd
import psycopg
import sklearn

from fastapi import FastAPI, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from psycopg.types.json import Jsonb
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Histogram,
    generate_latest,
)


logger = logging.getLogger("aiops")

ROOT = Path(__file__).resolve().parents[1]

ARTIFACTS = Path(
    os.environ.get("MODEL_DIR", str(ROOT / "artifacts"))
)

REQUESTS = Counter(
    "aiops_http_requests_total",
    "Inference HTTP requests",
    ["status"],
)

LATENCY = Histogram(
    "aiops_http_request_duration_seconds",
    "Inference HTTP request duration",
    buckets=(
        0.005, 0.01, 0.025, 0.05,
        0.1, 0.25, 0.5, 1, 2, 5, 10,
    ),
)

PREDICTIONS = Counter(
    "aiops_predictions_total",
    "Successfully persisted predictions",
    ["predicted_class"],
)

DB_ERRORS = Counter(
    "aiops_database_errors_total",
    "Database errors during prediction persistence",
)

FEATURE_MAPPING = {
    "product_type": "Type",
    "air_temperature_k": "Air temperature [K]",
    "process_temperature_k": "Process temperature [K]",
    "rotational_speed_rpm": "Rotational speed [rpm]",
    "torque_nm": "Torque [Nm]",
    "tool_wear_min": "Tool wear [min]",
}


class PredictionInput(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        allow_inf_nan=False,
        strict=True,
    )

    product_type: Literal["L", "M", "H"]
    air_temperature_k: float = Field(gt=0, le=1000)
    process_temperature_k: float = Field(gt=0, le=1000)
    rotational_speed_rpm: int = Field(gt=0, le=100000)
    torque_nm: float = Field(ge=0, le=10000)
    tool_wear_min: int = Field(ge=0, le=100000)


class PredictionOutput(BaseModel):
    request_id: str
    model_version: str
    predicted_failure: Literal[0, 1]
    failure_score: float
    classification_threshold: float


def connect_db():
    return psycopg.connect(
        host=os.environ.get("PGHOST", "db"),
        port=int(os.environ.get("PGPORT", "5432")),
        dbname=os.environ.get("PGDATABASE", "aiops"),
        user=os.environ.get("PGUSER", "aiops_app"),
        password=os.environ["PGPASSWORD"],
        connect_timeout=3,
        options="-c statement_timeout=3000",
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    model_path = ARTIFACTS / "model.joblib"

    metadata = json.loads(
        (ARTIFACTS / "model_metadata.json").read_text()
    )

    actual_hash = hashlib.sha256(
        model_path.read_bytes()
    ).hexdigest()

    if actual_hash != metadata["model_sha256"]:
        raise RuntimeError("Model artifact checksum mismatch")

    if sklearn.__version__ != metadata["scikit_learn_version"]:
        raise RuntimeError("Scikit-learn version mismatch")

    if metadata["features"] != list(FEATURE_MAPPING.values()):
        raise RuntimeError("Model feature contract mismatch")

    model = joblib.load(model_path)

    # Limit inference parallelism to match container resources.
    if "model__n_jobs" in model.get_params():
        model.set_params(model__n_jobs=1)

    app.state.model = model
    app.state.metadata = metadata

    logger.info(
        "Loaded model version %s",
        metadata["model_version"],
    )

    yield


app = FastAPI(
    title="AI Infrastructure & Operations Platform",
    version="1.0.0",
    lifespan=lifespan,
)


@app.middleware("http")
async def request_metrics(request: Request, call_next):
    if request.url.path != "/predict":
        return await call_next(request)

    started = time.perf_counter()
    status = "500"

    try:
        response = await call_next(request)
        status = str(response.status_code)
        return response
    finally:
        REQUESTS.labels(status=status).inc()
        LATENCY.observe(time.perf_counter() - started)


@app.get("/health/live")
def liveness():
    return {"status": "alive"}


@app.get("/health/ready")
def readiness():
    if not hasattr(app.state, "model"):
        raise HTTPException(503, "Model unavailable")

    try:
        with connect_db() as conn:
            conn.execute(
                "SELECT 1 FROM predictions LIMIT 1"
            )
    except psycopg.Error:
        raise HTTPException(503, "Database unavailable")

    return {"status": "ready"}


@app.get("/version")
def version():
    metadata = app.state.metadata

    return {
        "model_version": metadata["model_version"],
        "model_type": metadata["model_type"],
        "classification_threshold": (
            metadata["classification_threshold"]
        ),
        "score_calibrated": False,
    }


@app.get("/metrics", include_in_schema=False)
def metrics():
    return Response(
        content=generate_latest(),
        headers={"Content-Type": CONTENT_TYPE_LATEST},
    )


@app.post("/predict", response_model=PredictionOutput)
def predict(payload: PredictionInput):
    started = time.perf_counter()

    inputs = payload.model_dump()

    frame = pd.DataFrame([{
        target: inputs[source]
        for source, target in FEATURE_MAPPING.items()
    }])

    metadata = app.state.metadata
    model = app.state.model

    score = float(model.predict_proba(frame)[0, 1])
    threshold = metadata["classification_threshold"]
    prediction = int(score >= threshold)

    request_id = str(uuid4())

    processing_ms = (
        time.perf_counter() - started
    ) * 1000

    try:
        with connect_db() as conn:
            conn.execute(
                """
                INSERT INTO predictions (
                    request_id,
                    model_version,
                    input_features,
                    predicted_failure,
                    failure_score,
                    processing_ms
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    request_id,
                    metadata["model_version"],
                    Jsonb(inputs),
                    prediction,
                    score,
                    processing_ms,
                ),
            )
    except psycopg.Error:
        DB_ERRORS.inc()
        logger.warning("Prediction persistence failed")
        raise HTTPException(
            status_code=503,
            detail="Prediction persistence unavailable",
        )

    PREDICTIONS.labels(
        predicted_class=str(prediction)
    ).inc()

    return PredictionOutput(
        request_id=request_id,
        model_version=metadata["model_version"],
        predicted_failure=prediction,
        failure_score=score,
        classification_threshold=threshold,
    )
