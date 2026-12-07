# AI Infrastructure & Operations Platform

A local AI infrastructure lab for deploying, scaling,
monitoring, securing, and recovering machine learning
workloads using Kubernetes.

## Status

Under active development.

Local Kubernetes infrastructure and the ML training pipeline have been implemented and verified.

Containerized inference and PostgreSQL integration have been verified using Docker Compose. The workload has also been deployed and verified in Kubernetes.

## Documentation

- [Environment](docs/ENVIRONMENT.md)
- [Project progress](docs/PROJECT_PROGRESS.md)
- [Test results](docs/TEST_RESULTS.md)

## Verified machine learning results

Random Forest classification on the synthetic AI4I benchmark:

| Metric | Held-out result |
|---|---:|
| Accuracy | 97.95% |
| Precision | 69.57% |
| Recall | 70.59% |
| F1 | 70.07% |
| Average precision | 73.87% |
| ROC-AUC | 96.61% |

Evaluation used 2,000 held-out observations.
Model and threshold selection used development data only.

See [dataset attribution](data/README.md) and
[model evaluation](analytics/exports/model_test_results.csv).

These results are benchmark-specific and are not evidence
of real-world predictive maintenance reliability.

## Verified application capabilities

- FastAPI inference with a versioned Random Forest model.
- PostgreSQL prediction persistence.
- Strict input validation.
- Separate liveness and readiness checks.
- Non-root inference container.
- Restricted database application role.
- Prometheus request, latency and database error metrics.
- 15/15 automated integration checks passed.
- Controlled database failure and recovery verified.

See [integration evidence](docs/evidence/phase-b-integration.json).

These application tests were performed in Docker Compose.

## Verified Kubernetes capabilities

- Two inference replicas on a dedicated kind cluster.
- Deployment, StatefulSet, Services and persistent storage.
- Configuration and credential separation.
- Resource requests, limits and health probes.
- Nine Kubernetes smoke checks passed.
- PostgreSQL Pod replacement preserved all existing records.
- Pod replacement observed in 5.842 seconds.
- Service readiness observed in 6.823 seconds.

See [Kubernetes smoke evidence](docs/evidence/phase-c-smoke.json)
and [persistence evidence](docs/evidence/phase-c-persistence.json).

This is a single-node infrastructure lab, not a production HA cluster.

## Verified autoscaling and performance

During a bounded 150-second in-cluster inference experiment:

- Kubernetes automatically scaled the API from 2 to 4 replicas
  and returned it to 2 after the load ended.
- 11,726 prediction requests succeeded with zero observed failures.
- Throughput: 78.17 requests/second.
- p95 client-observed latency: 80.97 ms.
- Net new PostgreSQL records matched all successful requests.

See [autoscaling evidence](docs/evidence/phase-d-autoscaling.json).

Results describe one synthetic local load test, not production
availability or maximum sustainable throughput.

## Verified monitoring and resilience

- Prometheus per-replica metrics collection.
- Kubernetes workload-state monitoring.
- Provisioned twelve-panel Grafana dashboard.
- API Pod replacement under continuous inference traffic.
- Faulty image detection and deployment rollback.
- 400 successful requests across both resilience experiments,
  with zero observed client failures.

See the Phase E evidence in `docs/evidence/`.

## Verified security and recovery

- Kubernetes namespace-scoped RBAC with 18 successful checks.
- Actual runtime security controls verified on two API replicas.
- Trivy vulnerability and configuration assessment.
- High-severity configuration findings reduced from 8 to 7.
- Separate patched image candidate reduced findings from 387 to 376.
- PostgreSQL backup and restoration of 12,329 identical records.
- Asset register, risk register and recovery runbook.

Residual vulnerabilities remain. The patched candidate is not deployed.
See [Risk register](docs/RISK_REGISTER.md) for limitations.


## Power BI analytics

Two interactive analytical report pages covering infrastructure
operations, scalability, security, recovery and ML quality.

All 26 reported DAX validation checks matched expected results.

See [Power BI report and instructions](analytics/powerbi/README.md).

## Continuous integration

GitHub Actions reproduces the ML pipeline, validates the
dataset checksum, builds the inference container, runs
application integration tests, and performs security scans.

Verified hosted execution: 15/15 integration checks.
Final local Kubernetes verification: 11/11 checks.

Evidence is available in docs/evidence/.
Security scanning is an assessment, not a vulnerability-free
deployment certification.
