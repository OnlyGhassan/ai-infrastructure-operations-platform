# Deployment and reproduction

The original lab was tested December 5–7, 2026 on Windows 11, Ubuntu 24.04.3 WSL 2, Python 3.12.3, Docker 28.4.0 / Compose 2.39.2, kind 0.33.0 and Kubernetes 1.35.8. Follow the root README for dependency setup, dataset verification, training, local credentials and the Compose integration path first. This guide consolidates the previously executed component steps; the consolidated guide has not itself been rerun on a fresh machine. Use an isolated lab and never apply these commands to a production cluster.

## Dedicated Kubernetes environment

Install compatible kind and kubectl using their official instructions and verified release checksums. Run from the root of a fresh clone, after the CPU quick start. Keep local credentials and kubeconfig outside version control. Reuse the existing dedicated cluster if this is the original lab; do not recreate it.

```bash
mkdir -p .local
# Fresh lab ONLY: verify this cluster name is not already in use.
kind get clusters
kind create cluster --name aiops-local --config kubernetes/kind-config.yaml \
    --kubeconfig "$PWD/.local/kubeconfig"
export KUBECONFIG="$PWD/.local/kubeconfig"
test "$(kubectl config current-context)" = kind-aiops-local
kubectl get nodes
```

Build the local image and stop Compose without removing its database volume. Use the existing archive-based image import helper to avoid the Docker containerd image-store issue observed in Phase C.

```bash
docker compose build api
docker compose down
docker pull --platform linux/amd64 postgres:16.16-bookworm
bash scripts/load_kind_images.sh aiops-inference:v1 postgres:16.16-bookworm
kubectl apply -f kubernetes/namespace.yaml
kubectl apply -f kubernetes/config.yaml
kubectl -n aiops create secret generic aiops-db-secret \
  --from-env-file=.env --dry-run=client -o yaml | kubectl apply --server-side -f -
kubectl -n aiops create configmap postgres-init \
  --from-file=01-init.sql=database/01-init.sql --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f kubernetes/postgres.yaml
kubectl -n aiops rollout status statefulset/postgres --timeout=180s
kubectl apply -f kubernetes/api.yaml
kubectl -n aiops rollout status deployment/aiops-api --timeout=180s
kubectl apply -k kubernetes/metrics-server
kubectl -n kube-system rollout status deployment/metrics-server --timeout=180s
kubectl apply -f kubernetes/hpa.yaml
kubectl apply -f security/operator-rbac.yaml
kubectl -n aiops get deployments,statefulsets,hpa,pvc
```

The original deployment is amd64. The metrics-server Kustomize overlay uses insecure kubelet TLS for local compatibility only. Do not rotate existing database credentials simply by replacing the Secret: database initialization runs on a fresh volume, not an already initialized database.

## Monitoring

```bash
kubectl apply -f monitoring/namespace.yaml
kubectl apply -f monitoring/discovery.yaml
python - <<'PY'
import secrets
from pathlib import Path
p = Path('.local/grafana.env')
if not p.exists():
    with p.open('x') as f:
        p.chmod(0o600)
        f.write('GF_SECURITY_ADMIN_PASSWORD=' + secrets.token_hex(24) + '\n')
PY
kubectl -n monitoring create secret generic grafana-admin \
  --from-env-file=.local/grafana.env --dry-run=client -o yaml | kubectl apply --server-side -f -
kubectl -n monitoring create configmap prometheus-config \
  --from-file=prometheus.yml=monitoring/prometheus.yaml --dry-run=client -o yaml | kubectl apply -f -
kubectl -n monitoring create configmap grafana-datasource \
  --from-file=datasource.yaml=monitoring/grafana-datasource.yaml --dry-run=client -o yaml | kubectl apply -f -
kubectl -n monitoring create configmap grafana-provider \
  --from-file=provider.yaml=monitoring/grafana-provider.yaml --dry-run=client -o yaml | kubectl apply -f -
kubectl -n monitoring create configmap grafana-dashboards \
  --from-file=dashboard.json=monitoring/dashboard.json --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f monitoring/workloads.yaml
kubectl -n monitoring get deployments,pods
```

Check the config map mounts in `monitoring/workloads.yaml` if adapting the provisioning. Keep the Grafana password local. In separate terminals, with the dedicated kubeconfig exported:

```bash
kubectl -n monitoring port-forward service/grafana 3000:3000 --address 127.0.0.1
# separate terminal
kubectl -n monitoring port-forward service/prometheus 9090:9090 --address 127.0.0.1
```

Grafana: http://localhost:3000/d/aiops-overview ; Prometheus: http://localhost:9090/targets . Log in with the configured Grafana admin credentials. Check all workloads are ready before testing.

## Demo and verification

```bash
source ./activate.sh
kubectl get nodes
kubectl -n aiops get deployments,statefulsets,hpa,pvc
kubectl -n monitoring get deployments
python tests/final_end_to_end.py
```

The final test performs one valid database insert and rejects an invalid request. It writes its own evidence JSON, and needs an available local port 18080. Do not repeat destructive operational experiments on a database you need to preserve. Read `tests/kubernetes_autoscaling.py`, `tests/kubernetes_operations.py`, `tests/database_recovery.py` and the recovery runbook before running the original controlled experiments; their scripts may have assumptions from the historical test sequence. Do not treat old measured counts as expected values for a new database.

Security assessments: `bash scripts/install_trivy.sh`, `bash scripts/security_scan.sh`, `python scripts/summarize_security_scan.py`. The hosted CI file provides the verified clean execution sequence. A completed scan does not mean an image passed a vulnerability gate. Scan counts can change as upstream vulnerability data changes.

Power BI: see `analytics/powerbi/README.md` for opening the PBIX and changing the DataFolder parameter. Keep the original CSV snapshots for historical validation. GPU: see `gpu/README.md` and run the separate GPU wrapper on a compatible system.

## Shutdown and cleanup

Stop port forwards with Ctrl+C. `docker compose down` stops Compose and retains its volume. For the original kind cluster, keep the node container and persistent data; quit Docker Desktop normally and restart it when needed. Confirm the node and workloads are ready after restarting. If the original node is stopped, use `docker start aiops-local-control-plane`, then verify readiness. Avoid Docker prune commands, deleting volumes, or deleting the kind cluster if you need the original evidence or database.

Only for a disposable lab after backing up any data you wish to keep: `kind delete cluster --name aiops-local` deletes that cluster and its local data; `docker compose down --volumes` deletes the Compose project volume. Never run either against a lab you intend to keep.
