# Project Progress

Project: AI Infrastructure & Operations Platform
Started: 2026-12-05
Maximum duration: 3 days
Initial focused work budget: 24 hours

## Current phase: Phase D

Status: Phase C verified. Phase D ready to begin.

## Completed

- Reviewed project requirements and scope.
- Inspected Windows and WSL.
- Verified Python and Git availability.
- Verified Docker connectivity and container execution.
- Installed VS Code WSL extension/server.
- Verified GPU visibility in Windows and WSL.
- Inspected remaining development prerequisites.
- Identified an existing Docker Desktop cluster.

## Decisions

- WSL-first development.
- Retain existing Ubuntu, Python and Docker versions.
- Use dedicated single-node kind cluster.
- Preserve existing Kubernetes configuration.
- Use minimal monitoring to manage available RAM.
- Prioritize verified CPU infrastructure.
- Limit optional GPU integration to two hours.
- Defer Helm and Terraform until core completion.

## Phase 0 verified achievements

- Initialized Git repository and Python virtual environment.
- Created project documentation and pinned cluster configuration.
- Disabled Docker Desktop Kubernetes.
- Installed kind v0.33.0 and kubectl v1.35.8.
- Verified both downloaded binary checksums.
- Created dedicated aiops-local Kubernetes cluster.
- Verified control plane, node and all 9 system Pods.
- Verified default StorageClass availability.
- Created and verified aiops namespace.
- Preserved existing default kubeconfig.
- Observed cluster memory usage of 558 MiB.

## Pending

- Commit Phase C milestone.
- Install and verify Kubernetes Metrics Server.
- Configure CPU-based Horizontal Pod Autoscaler.
- Generate bounded inference traffic inside Kubernetes.
- Measure scaling, latency, errors and recovery.
- Install Power BI Desktop before Phase G.

## Roadmap

| Phase | Description | Status |
|---|---|---|
| 0 | Environment and setup | VERIFIED |
| A | ML and evaluation | VERIFIED |
| B | API, database and Docker | VERIFIED |
| C | Kubernetes deployment | VERIFIED |
| D | HPA and load testing | NEXT |
| E | Monitoring and recovery | NOT STARTED |
| F | Security and backup | NOT STARTED |
| G | Power BI analytics | NOT STARTED |
| H | Documentation and final tests | NOT STARTED |
| I | Optional GPU and enhancements | NOT STARTED |

## Next checkpoint

Verified CPU-based horizontal autoscaling under inference load.

Focused elapsed time has not yet been measured.

## Phase A: Dataset and EDA checkpoint

Date: 2026-12-05

- Installed pinned ML dependencies successfully.
- pip check reported no broken requirements.
- Created requirements-ml.lock.txt.
- Downloaded official UCI AI4I dataset.
- Recorded dataset SHA-256.
- Verified 10,000 observations and 14 columns.
- Found zero missing values and duplicate rows.
- Found zero repeated feature rows.
- Selected six legitimate input features.
- Excluded identifiers and failure outcome columns.
- Created stratified 80/20 split using seed 42.
- Development set: 8,000 observations.
- Held-out test set: 2,000 observations.
- Development failures: 271 (3.3875%).
- Generated eight EDA and metadata exports.
- Repeated inspection with consistent reported results.

### Analytical findings

- Air/process temperature correlation: 0.876.
- Rotational speed/torque correlation: -0.874.
- Failure observations show higher mean torque
  and tool wear.
- Product type L has the highest observed failure rate.
- These are benchmark associations, not causal findings.

### Next verification

Review cross-validation, selected model, threshold,
held-out metrics and artifact reload results.

## Phase A: Final verified model results

- Selected model: Random Forest, 150 trees.
- Model version: ai4i-v1-d82acad3512b
- Training observations: 8000.
- Held-out observations: 2000.
- Cross-validation: 5 stratified folds.
- Mean CV average precision: 0.7285.
- CV average precision standard deviation: 0.0187.
- Development-selected threshold: 0.3882993034587934.
- Accuracy: 0.9795.
- Precision: 0.6957.
- Recall: 0.7059.
- F1: 0.7007.
- Average precision: 0.7387.
- ROC-AUC: 0.9661.
- True positives: 48.
- True negatives: 1911.
- False positives: 21.
- False negatives: 20.
- Complete training execution: 3.001 seconds.
- Final selected model fitting: approximately 0.425 seconds.
- Serialized artifact: 1395186 bytes.
- Artifact reload verification: PASS.
- Kubernetes remained healthy during training.

### Limitations

- Synthetic benchmark, not real data-center telemetry.
- Random split measures within-benchmark performance.
- Failure score is not a calibrated probability.
- 20 of 68 actual test failures were missed.
- No further tuning against the held-out test set.

### Evidence

- analytics/exports/model_cv_results.csv
- analytics/exports/model_cv_folds.csv
- analytics/exports/model_test_results.csv
- analytics/exports/heldout_predictions.csv
- artifacts/model_metadata.json
- requirements-ml.lock.txt

## Phase B: Verified API and database integration

- Date: 2026-12-05.
- Phase A milestone: 13c1534.
- FastAPI: 0.165.1.
- Pydantic: 2.14.4.
- Uvicorn: 0.55.0.
- Psycopg: 3.3.9.
- Prometheus client: 0.26.0.
- PostgreSQL: 16.16-bookworm.
- Python container base: 3.12.16-slim-bookworm.
- Inference image: aiops-inference:v1.
- Reported image size: 693 MB.
- Observed initial image build: 59.9 seconds.
- Container UID/GID: 10001/10001.
- Integration tests: 15/15 PASS.
- API predictions matched the local model for both classes.
- Database records matched API response IDs and values.
- Five invalid input scenarios returned HTTP 422.
- Invalid requests did not create database records.
- Restricted application database privileges verified.
- During database failure, prediction and readiness returned 503.
- Liveness remained available with HTTP 200.
- Database error counter increased to 1.
- Observed restart-to-readiness recovery:
  2.340 seconds.
- Existing records survived database stop/start.
- Final persisted record count: 4.
- Evidence: docs/evidence/phase-b-integration.json.

### Limitations

- Tests were executed using local Docker Compose.
- Recovery measurement is restart-to-readiness,
  not total outage duration or production RTO.
- Database role permissions were inspected; actual
  denied SQL operations were not separately exercised.
- Kubernetes persistence, scaling, RBAC and
  disaster recovery remain to be verified.

## INC-001: Kubernetes image import incident

Date: 2026-12-05

- Phase B milestone committed: 992ad3a.
- Docker Compose services stopped successfully.
- Existing Compose database volume preserved.
- Initial kind load docker-image operation failed.
- Error: ctr referenced content digest not found.
- Docker containerd image store confirmed.
- Probable cause: multi-platform import incompatibility.
- Resolution: docker image save --platform linux/amd64,
  followed by kind load image-archive.
- Inference and PostgreSQL image imports verified.
- Kubernetes node remained Ready.
- No cluster recreation or image rebuild required.
- Recovery duration was not measured.
- Incident status: RESOLVED.

A reusable image-loading script was introduced.

Evidence:
- analytics/exports/incidents.csv
- scripts/load_kind_images.sh

Phase C application deployment can now continue.

## Phase C: Verified Kubernetes deployment

Date: 2026-12-05

- Phase B milestone: 992ad3a.
- Kubernetes: v1.35.8.
- Dedicated cluster: aiops-local.
- Namespace: aiops.
- Inference Deployment: 2/2 ready replicas.
- PostgreSQL StatefulSet: 1/1 ready replica.
- ClusterIP Service with two ready API endpoints.
- Headless PostgreSQL Service.
- PersistentVolumeClaim: 1 GiB, Bound.
- ConfigMaps, Secret and ServiceAccount configured.
- API resource requests and limits configured.
- Startup, readiness and liveness probes configured.
- Both API replicas running as UID 10001.
- Local port forwarding verified.
- Kubernetes smoke tests: 9/9 PASS.
- API predictions matched the local ML model.
- Both prediction classes persisted successfully.
- Image import incident INC-001 resolved.

### Persistent storage and recovery

- PostgreSQL Pod replacement verified using different UIDs.
- Original PVC and PV identities remained unchanged.
- Existing records preserved: 2.
- Existing record checksums matched exactly.
- Pod replacement: 5.842 seconds.
- Observed service recovery: 6.823 seconds.
- New prediction successfully persisted after recovery.
- Final record count: 3.
- Both API Pods remained running with zero container restarts.
- Available WSL memory after the experiment: 5.4 GiB.

### Limitations

- Single-node Kubernetes lab, not node-level HA.
- PostgreSQL has a single replica.
- Local storage is not protection against node or disk loss.
- Recovery times are observed test intervals,
  not continuously measured client outage durations.
- Backup/restore, HPA and formal security tests remain pending.

### Evidence

- docs/evidence/phase-c-smoke.json
- docs/evidence/phase-c-persistence.json
- analytics/exports/incidents.csv
- kubernetes/api.yaml
- kubernetes/postgres.yaml
- scripts/load_kind_images.sh
