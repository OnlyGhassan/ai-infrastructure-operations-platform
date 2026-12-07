# AI Infrastructure & Operations Platform

**An evidence-backed, local AI infrastructure lab for deploying, scaling, observing, securing and recovering machine-learning workloads.**

[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](docs/ENVIRONMENT.md) [![Kubernetes](https://img.shields.io/badge/Kubernetes-1.35.8-326CE5?logo=kubernetes&logoColor=white)](kubernetes/) [![Docker](https://img.shields.io/badge/Docker-containerized-2496ED?logo=docker&logoColor=white)](compose.yaml) [![CUDA](https://img.shields.io/badge/CUDA-12.6-76B900?logo=nvidia&logoColor=white)](gpu/) [![Verified CI run](https://img.shields.io/badge/CI-15%2F15_passed-238636)](https://github.com/OnlyGhassan/ai-infrastructure-operations-platform/actions/runs/47901748698)

A personal engineering project built and tested on a Windows/WSL 2 workstation, December 5–7, 2026. It combines a CPU-based predictive-maintenance inference service with Kubernetes operations, observability, security assessment, disaster recovery, business intelligence and a separate GPU inference experiment.

[Architecture](#architecture) · [Measured results](#measured-results) · [Dashboards](#analytics-and-observability) · [Quick start](#quick-start) · [Evidence](#verification-and-evidence) · [Limitations](#limitations)

## Measured results

| Engineering area | Verified outcome |
|---|---|
| Inference load test | **11,726 / 11,726 successful requests**, 78.17 req/s, 80.97 ms p95 client latency |
| Horizontal scaling | **2 → 4 → 3 → 2 replicas**, CPU target 60% of request |
| Operational resilience | **400 / 400** requests succeeded across pod replacement and faulty-image rollback experiments |
| Database recovery | **12,329 records** restored with matching data checksum in **2.604 s** verified recovery time |
| Access controls | **18 / 18** RBAC checks; runtime hardening and restricted database role verified |
| ML quality | **97.95% accuracy**, 70.07% F1, 73.87% average precision on 2,000 held-out synthetic observations |
| Business intelligence | **26 / 26** DAX validation checks; two interactive Power BI report pages |
| Hosted CI | **15 / 15** integration checks; reproducible training and security scanning |
| Final Kubernetes check | **11 / 11** checks; 12,330 persisted predictions after final valid request |
| GPU inference | **6.44–7.64×** speedup at batch 1; **15.45–16.53×** at batch 16 against a four-thread CPU baseline |

These are measured results from bounded local experiments, not production SLAs, long-term availability or maximum capacity guarantees. GPU timings exclude model loading and host-device transfers.

## Architecture

```mermaid
flowchart TB
    DATA[UCI AI4I 2020 dataset] --> ML[Python / scikit-learn training]
    ML --> MODEL[Versioned Random Forest artifact]
    MODEL --> IMG[Docker inference image]
    subgraph K8S[Local single-node kind cluster]
        CLIENT[In-cluster load job / local test client] --> SVC[API ClusterIP Service]
        SVC --> API[FastAPI Deployment: 2–4 replicas]
        API --> DB[(PostgreSQL StatefulSet)]
        DB --> PVC[(1 GiB persistent volume)]
        MS[Metrics Server] --> HPA[Horizontal Pod Autoscaler]
        HPA --> API
        API --> PROM[Prometheus]
        KSM[kube-state-metrics] --> PROM
        PROM --> GRAF[Grafana dashboard]
    end
    IMG --> API
    DB --> EXPORT[Historical CSV snapshots]
    PROM --> EXPORT
    ML --> EXPORT
    EXPORT --> BI[Power BI Desktop]
    DB --> BACKUP[Local backup and restore drill]
    CI[GitHub Actions] --> VERIFY[Train / build / test / scan]
    subgraph GPU[Separate Docker GPU experiment]
        CUDA[PyTorch + CUDA 12.6] --> RESNET[Pretrained ResNet-18]
        RESNET --> RTX[RTX 4050 Laptop GPU]
    end
```

The Kubernetes inference deployment is CPU-based. The GPU experiment is independent; GitHub Actions validates the CPU application in Docker Compose rather than deploying to the local Kubernetes cluster.

### Technology stack

| Layer | Implementation |
|---|---|
| Host and orchestration | Windows 11, Ubuntu 24.04 on WSL 2, Docker Desktop, kind, Kubernetes, kubectl |
| ML | Python 3.12, pandas, NumPy, scikit-learn 1.7.2, joblib |
| API and persistence | FastAPI, Pydantic, Uvicorn, psycopg, PostgreSQL 16 |
| Platform operations | Deployments, StatefulSets, Services, PVC, HPA, Metrics Server, Kustomize |
| Observability | Prometheus, Grafana, kube-state-metrics, PromQL |
| Security and recovery | RBAC, non-root containers, read-only filesystem, restricted database role, Trivy, pg_dump/pg_restore |
| Analytics | Power BI Desktop, Power Query M, DAX, CSV snapshots |
| CI | GitHub Actions, pinned action SHAs, dependency locks, regression tests |
| GPU | NVIDIA RTX 4050 Laptop GPU, PyTorch 2.8.0, Torchvision 0.23.0, CUDA 12.6 |

## Machine learning and inference

The [UCI AI4I 2020 Predictive Maintenance Dataset](https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset) contains 10,000 synthetic industrial observations. Six input features describe product type, air and process temperatures, rotational speed, torque and tool wear. Identifiers and failure-mode flags are excluded from training. A stratified 8,000/2,000 split and five-fold development cross-validation are used; model and threshold selection do not use held-out labels.

| Held-out metric | Random Forest |
|---|---:|
| Accuracy | 97.95% |
| Precision | 69.57% |
| Recall | 70.59% |
| F1 | 70.07% |
| Average precision | 73.87% |
| ROC-AUC | 96.61% |

| Actual / predicted | Normal | Failure |
|---|---:|---:|
| Normal | 1,911 | 21 |
| Failure | 20 | 48 |

Random Forest outperformed the dummy and logistic-regression baselines in development average precision. The operating threshold is approximately 0.3883, selected using out-of-fold development predictions. The failure score is uncalibrated; this is classification of failure at the observation, not a validated future-failure forecasting system.

[Dataset attribution](data/README.md) · [Model metrics](analytics/exports/model_test_results.csv) · [Model metadata](artifacts/model_metadata.json)

## Platform operations

- **Deployment:** two API replicas with health probes, resource requests and limits; PostgreSQL single-replica StatefulSet and persistent storage.
- **Scaling:** a 150-second experiment using eight concurrent workers, with 11,726 successes and no observed failures. Peak sampled CPU was 531% of CPU request, not 531% of physical CPU capacity.
- **Recovery:** database pod replacement preserved existing records; observed service readiness took 6.823 s. API pod replacement took 5.126 s. Faulty image detection took 2.778 s and rollback took 1.017 s in the separate resilience drill.
- **Security:** 16 RBAC permission checks plus two actual authorization checks; non-root API replicas, dropped capabilities, no privilege escalation, read-only root filesystem and restricted database permissions. Trivy found residual vulnerabilities; a separate, undeployed patched candidate reduced findings from 387 to 376. Configuration findings fell from 32 to 31.
- **Backup:** a local PostgreSQL archive was restored into a separate database on the same server, and the full data checksum matched. No offsite or full-host disaster-recovery test was performed.

## Analytics and observability

Prometheus scrapes application metrics per replica, and kube-state-metrics provides Kubernetes workload-state metrics. Grafana is provisioned with a twelve-panel dashboard. The original verified Prometheus configuration had four healthy scrape targets and passed eight verification queries.

The Power BI report uses 12 analytical tables, parameterized Power Query transformations and 26 validated DAX results. It consumes historical snapshots rather than a continuous live connection.

### Infrastructure Operations

![Infrastructure operations Power BI dashboard](analytics/powerbi/screenshots/infrastructure_operations.png)

### Predictive Maintenance & Model Quality

![Model quality Power BI dashboard](analytics/powerbi/screenshots/model_quality.png)

[Power BI report and reproduction notes](analytics/powerbi/README.md) · [DAX validation results](analytics/powerbi/dax_validation.csv) · [Grafana dashboard definition](monitoring/dashboard.json)

## GPU/CUDA inference experiment

A separate Docker container executes actual CUDA matrix multiplication and pretrained ResNet-18 inference on an NVIDIA RTX 4050 Laptop GPU (6 GiB class VRAM). FP32 CPU/GPU outputs passed numerical checks, and top-1 predictions agreed on all tested synthetic inputs.

| Batch size | CPU mean latency | GPU mean latency | GPU throughput | Speedup |
|---:|---:|---:|---:|---:|
| 1 | 13.33 ms | 2.07 ms | 482.94 images/s | 6.44× |
| 16 | 211.99 ms | 12.83 ms | 1,247.39 images/s | 16.53× |

Second execution shown: five warm-ups and twenty measured iterations per configuration, four CPU threads, FP32, TF32 disabled, identical weights and inputs, CUDA synchronization. Peak PyTorch allocated memory at batch 16 was 162.13 MiB. Device telemetry observed 98% utilization, 287 MiB memory and 67°C; some readings were invalid, including unreliable power readings. No power-efficiency conclusion is drawn.

Run with `bash gpu/run_benchmark.sh` on a compatible GPU-enabled Docker installation. The wrapper is syntax-checked; its underlying Docker command was executed twice successfully. The model weights are downloaded from Torchvision, not committed. This is not a model-accuracy benchmark or Kubernetes GPU scheduling test.

[GPU methodology](gpu/README.md) · [GPU evidence](docs/evidence/phase-i-gpu-inference.json)

## Quick start

Use a fresh checkout on Linux or WSL 2 with Python 3.12, Docker and Compose, curl and unzip installed. These commands reproduce the same CPU training and Compose path exercised by CI. Avoid running them over an existing lab with data you intend to retain. See the [deployment guide](docs/DEPLOYMENT.md) for Kubernetes, monitoring, validation and cleanup.

```bash
git clone https://github.com/OnlyGhassan/ai-infrastructure-operations-platform.git
cd ai-infrastructure-operations-platform
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --only-binary=:all: -r requirements-ml.lock.txt
python -m pip check
mkdir -p data/raw
curl -fL --retry 3 \
  'https://archive.ics.uci.edu/static/public/601/ai4i+2020+predictive+maintenance+dataset.zip' \
  -o data/raw/ai4i.zip
unzip -o data/raw/ai4i.zip -d data/raw
sha256sum --check data/ai4i.sha256
python ml/inspect_dataset.py
python ml/train_model.py
python tests/ci_model_validation.py
```

Create fresh local credentials (do not commit `.env`):

```bash
python - <<'PY'
import secrets
from pathlib import Path
p = Path('.env')
with p.open('x') as f:
    p.chmod(0o600)
    for key in ('POSTGRES_PASSWORD', 'DB_APP_PASSWORD'):
        f.write(f'{key}={secrets.token_hex(32)}\n')
PY
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 180
curl -fsS http://127.0.0.1:8000/health/ready
```

### Example prediction

```bash
curl -fsS http://127.0.0.1:8000/predict \
  -H 'Content-Type: application/json' \
  -d '{"product_type":"M","air_temperature_k":300.0,"process_temperature_k":310.0,"rotational_speed_rpm":1500,"torque_nm":40.0,"tool_wear_min":100}'
```

The response includes a request ID, predicted class, failure score and model version. A successful response is returned after the prediction is persisted. Interactive API documentation is available at `http://127.0.0.1:8000/docs`.

```bash
python tests/integration_api.py  # controlled DB stop/start; fresh lab only
docker compose down            # retains the database volume
```

Training and tests can regenerate tracked evaluation and evidence files in your working copy. The committed historical evidence describes the original experiments; do not overwrite it unintentionally.

## Verification and evidence

| Capability | Evidence |
|---|---|
| API integration | [Phase B JSON](docs/evidence/phase-b-integration.json) |
| Kubernetes smoke and persistence | [Smoke](docs/evidence/phase-c-smoke.json), [persistence](docs/evidence/phase-c-persistence.json) |
| Autoscaling and latency | [Phase D JSON](docs/evidence/phase-d-autoscaling.json), [samples](analytics/exports/autoscaling_samples.csv) |
| Monitoring and resilience | [Monitoring](docs/evidence/phase-e-monitoring.json), [operations](docs/evidence/phase-e-operations.json) |
| Security | [RBAC](docs/evidence/phase-f-rbac.json), [runtime](docs/evidence/phase-f-runtime.json), [image rescan](docs/evidence/phase-f-image-rescan.json) |
| Backup and restore | [Phase F recovery](docs/evidence/phase-f-database-recovery.json) |
| Power BI | [Data export](docs/evidence/phase-g-data-export.json), [DAX checks](docs/evidence/phase-g-powerbi-validation.json) |
| CI | [Hosted run](https://github.com/OnlyGhassan/ai-infrastructure-operations-platform/actions/runs/47901748698), [local evidence summary](docs/evidence/phase-h-ci-validation.json) |
| Final smoke test | [Phase H E2E](docs/evidence/phase-h-final-e2e.json) |
| GPU | [CUDA](docs/evidence/phase-i-cuda-benchmark.json), [inference](docs/evidence/phase-i-gpu-inference.json), [telemetry](docs/evidence/phase-i-gpu-monitoring.json) |

The verified hosted workflow reproduced training metrics, built the container, passed 15 integration checks and completed Trivy scans in 2m 26s. The final Kubernetes smoke test independently passed 11 checks. Security scanning is an assessment, not a vulnerability gate. The links point to historical verified runs rather than implying every later commit was tested.

## Repository map

```text
app/                   FastAPI inference service
ml/                    Dataset inspection and model training
data/                  Dataset attribution, checksum and split
artifacts/             Model metadata (binary regenerated locally)
database/              PostgreSQL initialization and grants
kubernetes/            Workload manifests, HPA and Metrics Server
monitoring/            Prometheus, Grafana and workload discovery
security/              RBAC and candidate image hardening
scripts/               Load, operations, scan and export utilities
tests/                 Integration and operational verification
analytics/             CSV snapshots and Power BI report
gpu/                   CUDA inference experiment
.github/workflows/     Hosted CI and runner diagnostic
docs/                  Operational documentation and measured evidence
```

## Limitations

This is a single-machine, single-node lab with a single database replica. It is not a production high-availability platform, a real industrial prediction system or an enterprise GPU cluster. No production authentication, offsite disaster recovery, multi-node GPU scheduling, distributed training, automated production deployment, Helm or OpenShift implementation is claimed. Monitoring storage is ephemeral; external alert delivery is not verified. Metrics Server uses insecure kubelet TLS only for local compatibility. Residual vulnerabilities remain, and the patched inference candidate is not deployed. The original 12,329-record Power BI snapshot intentionally differs from the final 12,330 live records after the last smoke test.

## Documentation and attribution

[Deployment and reproduction](docs/DEPLOYMENT.md) · [Test results](docs/TEST_RESULTS.md) · [Environment](docs/ENVIRONMENT.md) · [Project progress](docs/PROJECT_PROGRESS.md) · [Asset register](docs/ASSET_REGISTER.md) · [Risk register](docs/RISK_REGISTER.md) · [Recovery runbook](docs/RECOVERY_RUNBOOK.md)

Data: Stefan Matzka, AI4I 2020 Predictive Maintenance Dataset, UCI Machine Learning Repository, DOI: [10.24432/C5HS5C](https://doi.org/10.24432/C5HS5C), CC BY 4.0. See the dataset attribution and upstream library/model terms. Third-party model weights and packages are not redistributed by this repository. Public visibility alone does not grant an open-source license for the project code.
