# Infrastructure Asset Register

Assessment date: 2026-12-06
Environment: Local development and infrastructure lab
Owner: Project maintainer

| ID | Asset | Version / Configuration | Criticality | Dependencies | Recovery strategy |
|---|---|---|---|---|---|
| A-01 | Windows / WSL2 | Windows 11 / Ubuntu 24.04 | High | Laptop, storage | Restore host and environment |
| A-02 | Docker Desktop | 4.46.0 | High | Windows, WSL2 | Restart Docker engine |
| A-03 | Kubernetes cluster | kind / Kubernetes 1.35.8 | High | Docker | Recreate from manifests if required |
| A-04 | Inference API | aiops-inference:v1 | High | ML model, PostgreSQL | Deployment reconciliation or rollback |
| A-05 | ML model | ai4i-v1-d82acad3512b | High | Python, scikit-learn, training data | Reproduce training and verify checksum |
| A-06 | PostgreSQL | 16.16-bookworm | High | Persistent storage | Logical backup and restore |
| A-07 | Persistent volume | 1 GiB, local-path | High | kind node storage | Restore data from external backup |
| A-08 | Metrics Server | 0.9.1 | Medium | Kubernetes, kubelet | Reapply versioned manifest |
| A-09 | Prometheus | 3.13.5 | Medium | API and Kubernetes metrics | Reapply monitoring configuration |
| A-10 | Grafana | 13.3.0 | Medium | Prometheus | Reprovision dashboard and data source |
| A-11 | kube-state-metrics | 2.19.1 | Medium | Kubernetes API, RBAC | Reapply hardened deployment |
| A-12 | Trivy | 0.77.0 | Medium | Vulnerability database | Reinstall and rescan |
| A-13 | Credentials | Local files and Kubernetes Secrets | High | Host and cluster access controls | Regenerate securely and rotate |
| A-14 | Source code and evidence | Git repository | High | Local storage | Restore from versioned repository |
| A-15 | Database backups | PostgreSQL custom-format archives | High | WSL filesystem | Verify checksum and restore |
| A-16 | Patched image candidate | aiops-inference:security-candidate | Medium | Original inference image | Rebuild using candidate Dockerfile |

## Asset management boundaries

- No employer or customer data is used.
- All prediction inputs are synthetic or public dataset observations.
- Credentials, raw backups and kubeconfig are excluded from Git.
- The patched image candidate is not deployed.
- Monitoring history is temporary.
- The environment is not a production high-availability system.
