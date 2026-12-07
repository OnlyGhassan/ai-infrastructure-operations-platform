# Project Progress

Project: AI Infrastructure & Operations Platform
Started: 2026-12-05
Maximum duration: 3 days
Initial focused work budget: 24 hours

## Current phase: Final project closure

Status: Core technical implementation verified. Final documentation pending.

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

- Final README and reproducibility documentation.
- Project architecture and evidence index.
- Comprehensive project completion report.
- Repository privacy and public-publication review.

## Roadmap

| Phase | Description | Status |
|---|---|---|
| 0 | Environment and setup | VERIFIED |
| A | ML and evaluation | VERIFIED |
| B | API, database and Docker | VERIFIED |
| C | Kubernetes deployment | VERIFIED |
| D | HPA and load testing | VERIFIED |
| E | Monitoring and recovery | VERIFIED |
| F | Security and backup | VERIFIED |
| G | Power BI analytics | VERIFIED |
| H | Documentation and final tests | VERIFIED |
| I | Optional GPU and enhancements | VERIFIED (optional GPU scheduling not run) |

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

## Phase D: Verified horizontal autoscaling

Date: 2026-12-05

- Phase C milestone: bb8934b.
- Metrics Server v0.9.1 installed and verified.
- Release manifest checksum verified.
- Resource Metrics API available.
- HPA: minimum 2, maximum 4 replicas.
- CPU request: 100m per inference replica.
- CPU utilization target: 60%.
- Scale-down stabilization: 60 seconds.
- Load source: dedicated in-cluster Kubernetes Job.
- Concurrent workers: 8.
- Actual load duration: 150.009 seconds.
- Requests attempted: 11726.
- Successful requests: 11726.
- Failed requests: 0.
- Request success rate: 100.00%.
- Throughput: 78.17 requests/second.
- Mean latency: 28.98 ms.
- p50 latency: 19.72 ms.
- p95 latency: 80.97 ms.
- p99 latency: 147.75 ms.
- Maximum latency: 842.18 ms.
- Automatic replica scaling: 2 -> 4 -> 3 -> 2.
- Peak sampled CPU utilization: 531% of request.
- Cooldown observation: 115.402 seconds.
- Database rows before: 3.
- Database rows after: 11729.
- New database rows matched successful request count.
- Final available WSL memory: 5.3 GiB.
- Final application workloads healthy.

### Limitations

- Single bounded local experiment, not maximum capacity testing.
- Request success rate is not long-term service availability.
- Load test used repeated synthetic inference inputs.
- CPU target and resource allocations are lab settings.
- Metrics Server uses insecure kubelet TLS for local compatibility.
- Replica transition times are sampled observations.
- Duration measurements use the experiment's elapsed-time
  counters; UTC timestamps are retained as recorded.

### Evidence

- docs/evidence/phase-d-autoscaling.json
- analytics/exports/autoscaling_samples.csv
- analytics/exports/load_test_runs.csv
- kubernetes/hpa.yaml
- kubernetes/metrics-server/
- tests/kubernetes_autoscaling.py


## Phase E: Verified monitoring and incident operations

Date: 2026-12-06

- Phase D milestone: 429aa03.
- Prometheus 3.13.5, Grafana 13.3.0,
  kube-state-metrics 2.19.1 deployed.
- Four healthy Prometheus scrape targets.
- Eight PromQL verification queries passed.
- Twelve-panel Grafana dashboard provisioned as code.
- Dashboard browser rendering confirmed by user.
- Namespace-scoped monitoring permissions configured.
- PostgreSQL data survived overnight laptop shutdown.
- Database record count after Phase E: 12,329.

### Operational resilience

- API Pod replacement: 5.126 seconds.
- Faulty image detection: 2.778 seconds.
- Rollback: 1.017 seconds.
- Both original healthy replicas remained ready at fault detection.
- 400/400 prediction requests succeeded across both experiments.
- Net new database rows matched successful requests.
- Working inference image restored.

### Resolved incidents

- INC-003: Test subprocess timeout mismatch.
- INC-004: Grafana temporary storage limit eviction.
- Grafana volume limit increased from 512 MiB to 2 GiB.
- Unnecessary automatic plugin installations disabled.
- Grafana stability observed for
  368.160 seconds.
- 25 successful readiness samples.
- No Grafana Pod replacement or container restart observed.
- Final Grafana data volume consumption:
  2 MiB.

### Limitations

- Operational resilience tested under approximately 2 requests/sec.
- Zero observed request failures does not guarantee zero downtime.
- Monitoring history uses temporary storage.
- Grafana stability was verified over a bounded observation window.
- Dashboard rendering confirmed manually, not by browser automation.
- External alert delivery has not been tested.
- Recovery measurements are observed intervals, not production SLAs.

### Evidence

- docs/evidence/phase-e-monitoring.json
- docs/evidence/phase-e-operations-attempt-1.json
- docs/evidence/phase-e-operations.json
- docs/evidence/phase-e-grafana-stability.json
- analytics/exports/operational_requests.csv
- analytics/exports/incidents.csv


## Phase F: Verified security and database recovery

Date: 2026-12-06

- Phase E milestone: 29a7efc.
- 16 RBAC permission checks and two actual authorization checks passed.
- Runtime security verified on both inference replicas.
- Restricted PostgreSQL application permissions verified.
- Trivy 0.77.0 installed and executed.
- 44 priority vulnerability findings exported for assessment.
- Original inference image: 387 findings.
- Patched inference candidate: 376 findings.
- Candidate high findings reduced from 84 to 78.
- Candidate medium findings reduced from 160 to 155.
- Critical findings unchanged.
- Candidate model compatibility and dependency checks passed.
- Candidate was not deployed.
- PostgreSQL image unchanged, with 622 findings.
- Configuration findings reduced from 32 to 31.
- kube-state-metrics read-only root filesystem deployed.
- Monitoring verification passed after configuration hardening.
- Backup directory permissions: 700.
- Backup archive permissions: 600.
- Restored records: 12329.
- Full restored data checksum matched the source.
- Original database unchanged.
- Verified recovery: 2.604 seconds.

### Limitations

- Residual vulnerabilities remain open.
- SEC-03 covers scanning, assessment and demonstrated remediation,
  not a vulnerability-free or production-approved platform.
- Candidate image requires full regression testing before deployment.
- Restore test used a separate database on the same server.
- Backup is local, not offsite.
- Full infrastructure disaster recovery remains unverified.

### Documentation and evidence

- docs/ASSET_REGISTER.md
- docs/RISK_REGISTER.md
- docs/RECOVERY_RUNBOOK.md
- docs/evidence/phase-f-rbac.json
- docs/evidence/phase-f-runtime.json
- docs/evidence/phase-f-security-scan-baseline.json
- docs/evidence/phase-f-config-rescan.json
- docs/evidence/phase-f-image-rescan.json
- docs/evidence/phase-f-database-recovery.json
- analytics/exports/security_assessments.csv
- analytics/exports/security_priority_findings.csv


## Phase G: Verified Power BI analytics

Date: 2026-12-07

- Power BI Desktop installed and working.
- PostgreSQL export: 12,329 prediction records.
- Prometheus export: 308 samples, nine queries.
- Twelve analytical tables imported.
- Parameterized Power Query M function implemented.
- Explicit data typing and UTC normalization.
- One-to-many load-run relationship configured.
- DAX measures implemented for infrastructure and ML analytics.
- Two interactive analytical report pages created.
- Product-type slicer behavior verified.
- All 26 reported DAX validation checks passed.
- PBIX report and four evidence screenshots retained.

### Analytical boundaries

- Operational predictions are synthetic test traffic.
- Model quality uses 2,000 separate held-out observations.
- Request success rate is not long-term availability.
- Candidate image findings do not describe the deployed image.
- Missing monitoring observations and recovery durations remain null.
- Historical snapshots are not a continuous live Power BI connection.

### Evidence

- analytics/powerbi/
- docs/evidence/phase-g-data-export.json
- docs/evidence/phase-g-powerbi-validation.json


## Phase H: Continuous integration and final verification

- GitHub repository created and kept private.
- GitHub Actions workflow implemented with pinned action SHAs.
- Dataset downloaded and verified using SHA-256.
- ML training and regression checks reproduced on hosted Ubuntu.
- Identical held-out classification metrics reproduced.
- Docker image built successfully.
- All 15 application integration checks passed.
- Trivy image and configuration scans completed.
- Hosted CI completed in 2 minutes and 26 seconds.
- Verification artifacts downloaded and retained.
- Final Kubernetes end-to-end verification: 11/11 PASS.
- Database records increased from 12,329 to 12,330.
- Invalid input rejected without database insertion.

### CI troubleshooting

Initial workflow executions experienced startup failures.
A minimal runner diagnostic succeeded. Removing workflow
concurrency was followed by a successful full CI execution.
The underlying cause was not conclusively established.

### Evidence

- docs/evidence/phase-h-ci-validation.json
- docs/evidence/phase-h-final-e2e.json
- tests/final_end_to_end.py
- .github/workflows/ci.yaml


## Phase I: Local GPU/CUDA infrastructure

- NVIDIA RTX 4050 Laptop GPU verified through Windows and WSL.
- Docker GPU execution verified using NVIDIA CUDA N-body sample.
- PyTorch 2.8.0, CUDA 12.6 and Torchvision 0.23.0 verified.
- CUDA matrix multiplication passed numerical equivalence testing.
- Pretrained ResNet-18 inference verified on CPU and GPU.
- Identical top-1 outputs for all tested synthetic tensors.
- Two benchmark executions completed.
- Measured GPU speedup: 6.44x to 7.64x at batch size 1.
- Measured GPU speedup: 15.45x to 16.53x at batch size 16.
- Second execution achieved 1,247.39 images/second at batch size 16.
- GPU utilization, memory and temperature telemetry collected.
- Power telemetry contained unreliable readings.
- Kubernetes GPU scheduling was not attempted.
- Existing CPU-based predictive maintenance deployment remains intact.

### Evidence

- docs/evidence/phase-i-cuda-benchmark.json
- docs/evidence/phase-i-gpu-inference.json
- docs/evidence/phase-i-gpu-monitoring.json
- docs/evidence/phase-i-gpu-monitoring.csv
- gpu/benchmark.py

### Limitations

Inference timing excludes model loading and host-device transfers.
CPU baseline uses four threads. Inputs are synthetic.
This experiment is separate from the Random Forest API.
No GPU scheduling, distributed training or enterprise GPU cluster
management is claimed.
