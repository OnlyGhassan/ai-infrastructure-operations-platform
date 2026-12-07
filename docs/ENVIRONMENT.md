# Development Environment

Inspection date: 2026-12-05

## Verified environment

| Component | Observed value |
|---|---|
| Host OS | Windows 11 Home, build 26300 |
| CPU | Intel Core i7-13700H |
| CPU cores / threads | 14 / 20 |
| Host RAM | 15.75 GiB |
| Windows C: free space | 451.11 GiB |
| WSL version | 2.6.1.0 |
| Linux distribution | Ubuntu 24.04.3 LTS |
| Architecture | x86_64 |
| WSL kernel | 6.6.87.2 |
| WSL RAM | 7.6 GiB |
| WSL available RAM with Docker | 6.8 GiB |
| WSL swap | 2 GiB |
| Python | 3.12.3 |
| pip | 24.0 |
| Git | 2.43.0 |
| Docker Desktop | 4.46.0 |
| Docker Engine | 28.4.0 |
| Docker Compose | 2.39.2-desktop.1 |
| containerd | 1.7.27 |
| Docker context | default, local Unix socket |
| GPU | NVIDIA GeForce RTX 4050 Laptop |
| GPU VRAM | 6141 MiB |
| NVIDIA driver | 572.16 |
| Driver-reported CUDA support | 12.8 |
| VS Code WSL server | Installed; compatibility passed |

## Verified capabilities

- WSL 2 and Ubuntu operate successfully.
- Docker client connects to the Linux Docker engine.
- Docker hello-world container executes successfully.
- NVIDIA GPU is visible in Windows and WSL.
- /dev/dxg exists.
- Python venv package is installed.
- curl, wget, tar, unzip and sha256sum are available.

## Selected infrastructure

- kind: v0.33.0 (verified).
- Kubernetes: v1.35.8 (verified).
- kubectl: v1.35.8 (verified).
- Cluster: aiops-local.
- Context: kind-aiops-local.
- Namespace: aiops.
- Single-node local cluster.
- Dedicated project-local kubeconfig.
- Existing WSL memory allocation retained initially.

## Constraints and pending work

- Docker Desktop Kubernetes v1.32.2 was disabled.
- Existing default kubeconfig must be preserved.
- Power BI Desktop is not installed.
- Trivy installation is deferred to the security phase.
- Helm and Terraform are optional.
- Docker CUDA execution and Kubernetes GPU
  scheduling remain unverified.
- No paid cloud infrastructure is required.

## Verified Kubernetes cluster

- Cluster: aiops-local
- Context: kind-aiops-local
- Kubernetes client/server: v1.35.8
- kind: v0.33.0
- Both CLI binary checksums verified.
- Cgroup version: 2
- Node: aiops-local-control-plane
- Node OS: Debian GNU/Linux 13
- Node runtime: containerd 2.3.4
- Node status: Ready
- System Pods: 9/9 running and ready
- Pod restarts: 0
- Control-plane readiness wait: 16 seconds
- Default StorageClass: standard
- Storage provisioner: rancher.io/local-path
- Volume binding: WaitForFirstConsumer
- Reclaim policy: Delete
- Namespace: aiops (Active)
- Cluster container memory: 558 MiB
- Available WSL memory: 5.8 GiB
- Swap used: 0

These resource measurements are point-in-time observations.
PVC provisioning and application persistence remain untested.

## Verified application runtime

| Component | Version |
|---|---|
| Container Python | 3.12.16 |
| FastAPI | 0.165.1 |
| Pydantic | 2.14.4 |
| Uvicorn | 0.55.0 |
| Psycopg | 3.3.9 |
| Prometheus client | 0.26.0 |
| PostgreSQL | 16.16 |
| Scikit-learn | 1.7.2 |

Complete dependency versions: requirements-api.lock.txt.

Docker Compose validation completed successfully.
Both application and database services operated correctly.

## Autoscaling components

- Metrics Server: v0.9.1.
- Horizontal Pod Autoscaler API: autoscaling/v2.
- Resource Metrics API: metrics.k8s.io/v1beta1.
- Metrics Server kubelet TLS verification disabled for this local lab.

## Monitoring components

- Prometheus: 3.13.5.
- Grafana: 13.3.0.
- kube-state-metrics: 2.19.1.
- Prometheus retention: 24 hours, 512 MB target.
- Grafana data volume limit: 2 GiB.
- Automatic Grafana plugin preinstallation disabled.
- Monitoring volumes are temporary.

## Security assessment tooling

- Trivy: 0.77.0.
- Image assessments use linux/amd64 archives.
- Raw scanner reports retained under ignored .local directories.
- Patched image candidate retained separately from deployed image.


## Business intelligence

- Power BI Desktop installed and verified on Windows.
