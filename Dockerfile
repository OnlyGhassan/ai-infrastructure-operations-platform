FROM python:3.12.16-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1 \
    MKL_NUM_THREADS=1 \
    MODEL_DIR=/app/artifacts

WORKDIR /app

COPY requirements-api.lock.txt .

RUN python -m pip install \
    --only-binary=:all: \
    -r requirements-api.lock.txt \
    && python -m pip check

COPY app/ ./app/
COPY artifacts/model.joblib artifacts/model_metadata.json ./artifacts/

USER 10001:10001

EXPOSE 8000

CMD ["uvicorn", "app.main:app", \
     "--host", "0.0.0.0", "--port", "8000", \
     "--workers", "1", "--no-access-log"]
