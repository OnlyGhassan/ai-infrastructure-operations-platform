# Project Progress

Project: AI Infrastructure & Operations Platform
Started: 2026-12-05
Maximum duration: 3 days
Initial focused work budget: 24 hours

## Current phase: Phase B

Status: Phase A verified. Phase B ready to begin.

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

- Commit Phase A milestone.
- Implement FastAPI inference service.
- Implement PostgreSQL prediction persistence.
- Build and test the inference container.
- Verify health, validation and dependency failure behavior.
- Install Power BI Desktop before Phase G.

## Roadmap

| Phase | Description | Status |
|---|---|---|
| 0 | Environment and setup | VERIFIED |
| A | ML and evaluation | VERIFIED |
| B | API, database and Docker | NEXT |
| C | Kubernetes deployment | NOT STARTED |
| D | HPA and load testing | NOT STARTED |
| E | Monitoring and recovery | NOT STARTED |
| F | Security and backup | NOT STARTED |
| G | Power BI analytics | NOT STARTED |
| H | Documentation and final tests | NOT STARTED |
| I | Optional GPU and enhancements | NOT STARTED |

## Next checkpoint

Working containerized API with verified persistence.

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
