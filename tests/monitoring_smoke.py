import json
import time
from pathlib import Path
from datetime import datetime, timezone

from kubernetes_smoke import kubectl, get_json

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs/evidence/phase-e-monitoring.json"

CLIENT = """
import sys
import urllib.request

with urllib.request.urlopen(sys.argv[1], timeout=10) as response:
    print(response.read().decode())
"""


def main():
    pods = get_json("get", "pods", "-l", "app=aiops-api")["items"]
    pod = pods[0]["metadata"]["name"]

    base = "http://prometheus.monitoring.svc.cluster.local:9090"

    def fetch(url):
        return json.loads(kubectl(
            "exec", pod, "--",
            "python", "-c", CLIENT, url,
        ))

    from urllib.parse import urlencode

    def query(expression):
        response = fetch(
            base + "/api/v1/query?"
            + urlencode({"query": expression})
        )
        assert response["status"] == "success"
        return response["data"]["result"]

    report = {
        "test_id": "OPS-01",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "environment": "kind-aiops-local",
        "status": "FAIL",
    }

    try:
        for _ in range(18):
            targets = fetch(base + "/api/v1/targets")
            active = targets["data"]["activeTargets"]

            inference = [
                t for t in active
                if t["labels"].get("job") == "aiops-api"
                and t["health"] == "up"
            ]

            ksm = [
                t for t in active
                if t["labels"].get("job") == "kube-state-metrics"
                and t["health"] == "up"
            ]

            ready = query(
                'kube_deployment_status_replicas_ready'
                '{namespace="aiops",deployment="aiops-api"}'
            )

            if (
                len(inference) == 2
                and len(ksm) == 1
                and ready
                and float(ready[0]["value"][1]) == 2
            ):
                break

            time.sleep(5)
        else:
            raise RuntimeError("Monitoring targets not ready")

        report["targets"] = [
            {
                "job": t["labels"].get("job"),
                "instance": t["labels"].get("instance"),
                "health": t["health"],
                "last_error": t.get("lastError"),
            }
            for t in active
        ]

        expressions = {
            "healthy_api_targets": 'sum(up{job="aiops-api"})',
            "process_memory": 'process_resident_memory_bytes{job="aiops-api"}',
            "process_cpu": 'process_cpu_seconds_total{job="aiops-api"}',
            "ready_replicas":
                'kube_deployment_status_replicas_ready'
                '{namespace="aiops",deployment="aiops-api"}',
            "desired_replicas":
                'kube_horizontalpodautoscaler_status_desired_replicas'
                '{namespace="aiops",horizontalpodautoscaler="aiops-api"}',
            "container_restarts":
                'kube_pod_container_status_restarts_total'
                '{namespace="aiops",container="api"}',
            "prediction_counters":
                'aiops_predictions_total{job="aiops-api"}',
            "latency_histograms":
                'aiops_http_request_duration_seconds_count{job="aiops-api"}',
        }

        report["queries"] = {}

        for name, expression in expressions.items():
            result = query(expression)
            report["queries"][name] = result
            assert result, f"No data for {name}"
            print(f"[PASS] {name}: {result}", flush=True)

        report["grafana_health"] = fetch(
            "http://grafana.monitoring.svc.cluster.local:3000/api/health"
        )

        assert report["grafana_health"]["database"] == "ok"

        report["status"] = "PASS"

    finally:
        EVIDENCE.parent.mkdir(parents=True, exist_ok=True)
        EVIDENCE.write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
