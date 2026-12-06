# Infrastructure Recovery Runbook

Environment: kind-aiops-local
Application namespace: aiops
Monitoring namespace: monitoring

## Recovery objectives

Proposed lab RPO: 24 hours under a daily backup policy.
Proposed lab database restore target: 300 seconds.

The daily backup policy is not automated.
The full infrastructure RTO and actual disaster RPO are unverified.

## 1. Activate and inspect

    source ~/projects/ai-infrastructure-operations-platform/activate.sh
    kubectl get nodes
    kubectl -n aiops get deployments,statefulsets,pods,hpa,pvc
    kubectl -n monitoring get deployments,pods
    kubectl -n aiops get events --sort-by=.metadata.creationTimestamp

Confirm the Kubernetes context is kind-aiops-local.

## 2. API Pod failure

Inspect Pod status, logs, readiness and Service endpoints.

    kubectl -n aiops describe pod POD_NAME
    kubectl -n aiops logs POD_NAME --tail=100
    kubectl -n aiops get endpointslices

Allow the Deployment controller to reconcile.
Verify healthy replicas and successful prediction persistence.

Measured replacement readiness: 5.126 seconds.
Observed traffic result: 200/200 successful requests.

## 3. Faulty application rollout

    kubectl -n aiops rollout history deployment/aiops-api
    kubectl -n aiops describe deployment aiops-api

Identify the failed revision and inspect its Pods.
Select the known-good revision before running rollout undo.

    kubectl -n aiops rollout undo deployment/aiops-api --to-revision=REVISION
    kubectl -n aiops rollout status deployment/aiops-api --timeout=120s

Verified working image: aiops-inference:v1.

Measured faulty image detection: 2.778 seconds.
Measured rollback: 1.017 seconds.
Observed traffic result: 200/200 successful requests.

## 4. Container image import failure

Use the verified AMD64 archive import workaround.

    bash scripts/load_kind_images.sh aiops-inference:v1

Do not recreate the cluster solely to resolve an image import error.

## 5. Database Pod failure

Inspect the PostgreSQL Pod, StatefulSet, PVC and logs.
Never delete the PVC as a routine recovery action.

    kubectl -n aiops get statefulset postgres
    kubectl -n aiops get pvc pgdata-postgres-0
    kubectl -n aiops logs postgres-0 --tail=100

Verify database integrity and API readiness after recovery.

Measured Pod replacement: 5.842 seconds.
Observed service readiness: 6.823 seconds.
Existing prediction records preserved.

## 6. Logical database backup and restore

Stop synthetic traffic and manual predictions during the test.

    python tests/database_recovery.py

The script creates a PostgreSQL custom-format backup outside
the cluster, restores it to a uniquely named temporary database,
compares record counts and checksums, and removes the temporary DB.

Verified results:
- 12,329 records restored.
- Complete prediction-data checksum matched.
- Original database unchanged.
- Backup time: 0.467 seconds.
- Restore time: 0.466 seconds.
- Verified recovery interval: 2.604 seconds.

Keep the backup directory mode 700 and archive permissions 600.
Record the backup checksum and retain recovery evidence.

For a complete server loss, provision a compatible PostgreSQL
instance and securely recreate required roles and permissions
before restoring the application data.

Full server-loss restoration has not been tested.
The verified restore excluded ownership and privilege restoration.

## 7. Monitoring failure

    kubectl -n monitoring get deployments,pods
    kubectl -n monitoring get events --sort-by=.metadata.creationTimestamp
    kubectl -n monitoring logs deployment/grafana --tail=100

Check storage-limit evictions, resource usage and scrape targets.

INC-004 was resolved by disabling unnecessary Grafana plugin
preinstallation and increasing its data-volume limit to 2 GiB.

    python tests/monitoring_smoke.py

Reapply the versioned monitoring configuration if necessary.
Temporary monitoring history may be lost after Pod replacement.

## 8. Post-recovery verification

Verify the following before closing an incident:

- Expected workloads are ready.
- The database PVC remains bound.
- Inference image and model version are correct.
- Prediction requests succeed and persist.
- Monitoring targets and queries are healthy.
- Relevant data-integrity checks pass.
- Recovery actions and measured intervals are documented.

Record incidents in analytics/exports/incidents.csv.

Recovery intervals in this runbook describe controlled local
experiments, not production SLAs.
