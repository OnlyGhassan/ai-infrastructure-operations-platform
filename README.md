# AI Infrastructure & Operations Platform

A local AI infrastructure lab for deploying, scaling,
monitoring, securing, and recovering machine learning
workloads using Kubernetes.

## Status

Under active development.

Local Kubernetes infrastructure and the ML training pipeline have been implemented and verified.

Containerized inference and PostgreSQL integration have been verified using Docker Compose. Kubernetes workload deployment is next.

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
