import csv
import io
import json
import math
import subprocess

from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "analytics/exports"

KUBE = [
    "kubectl",
    "--kubeconfig", str(ROOT / ".local/kubeconfig"),
    "--context", "kind-aiops-local",
    "-n", "aiops",
]

PROMETHEUS = (
    "http://prometheus.monitoring.svc.cluster.local:9090"
)


def kubectl(*args):
    return subprocess.check_output(
        KUBE + list(args),
        text=True,
        timeout=120,
    ).strip()


def write_csv(name, rows, fields):
    path = OUT / name

    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Exported {name}: {len(rows)} records")


def export_predictions():
    query = """
        COPY (
            SELECT
                request_id,
                to_char(
                    created_at AT TIME ZONE 'UTC',
                    'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'
                ) AS created_at_utc,
                model_version,
                input_features->>'product_type'
                    AS product_type,
                (input_features->>'air_temperature_k')
                    ::double precision AS air_temperature_k,
                (input_features->>'process_temperature_k')
                    ::double precision AS process_temperature_k,
                (input_features->>'rotational_speed_rpm')
                    ::integer AS rotational_speed_rpm,
                (input_features->>'torque_nm')
                    ::double precision AS torque_nm,
                (input_features->>'tool_wear_min')
                    ::integer AS tool_wear_min,
                predicted_failure,
                failure_score,
                processing_ms
            FROM predictions
            ORDER BY created_at, request_id
        ) TO STDOUT WITH (FORMAT CSV, HEADER TRUE);
    """

    output = kubectl(
        "exec", "postgres-0", "--",
        "psql", "-X", "-q",
        "-v", "ON_ERROR_STOP=1",
        "-U", "aiops_admin",
        "-d", "aiops",
        "-c", query,
    )

    reader = csv.DictReader(io.StringIO(output))
    rows = list(reader)

    assert len(rows) == len({
        r["request_id"] for r in rows
    })

    count = int(kubectl(
        "exec", "postgres-0", "--",
        "psql", "-X", "-qAt",
        "-U", "aiops_admin", "-d", "aiops",
        "-c", "SELECT count(*) FROM predictions;",
    ))

    assert count == len(rows)

    write_csv(
        "live_predictions.csv",
        rows,
        reader.fieldnames,
    )

    return {
        "rows": len(rows),
        "normal_predictions": sum(
            r["predicted_failure"] == "0"
            for r in rows
        ),
        "failure_predictions": sum(
            r["predicted_failure"] == "1"
            for r in rows
        ),
        "mean_processing_ms": sum(
            float(r["processing_ms"]) for r in rows
        ) / len(rows),
    }


CLIENT = """
import sys
import urllib.request

with urllib.request.urlopen(sys.argv[1], timeout=30) as r:
    print(r.read().decode())
"""


def prometheus_query(endpoint, params):
    response = json.loads(kubectl(
        "exec", "deployment/aiops-api", "--",
        "python", "-c", CLIENT,
        PROMETHEUS + endpoint + "?"
        + urlencode(params),
    ))

    assert response["status"] == "success"

    return response["data"]


def export_prometheus():
    # Use Prometheus server time for the query window.
    current = prometheus_query(
        "/api/v1/query",
        {"query": "time()"},
    )

    end = int(float(current["result"][1]))
    start = end - 4 * 60 * 60

    expressions = {
        "healthy_targets":
            'sum(up{job="aiops-api"})',

        "ready_replicas":
            'kube_deployment_status_replicas_ready'
            '{namespace="aiops",deployment="aiops-api"}',

        "desired_replicas":
            'kube_horizontalpodautoscaler_status_desired_replicas'
            '{namespace="aiops",horizontalpodautoscaler="aiops-api"}',

        "request_rate":
            'sum(rate(aiops_http_requests_total'
            '{job="aiops-api"}[2m]))',

        "successful_request_rate":
            'sum(rate(aiops_http_requests_total'
            '{job="aiops-api",status="200"}[2m]))',

        "prediction_rate":
            'sum(rate(aiops_predictions_total'
            '{job="aiops-api"}[2m]))',

        "server_p95_ms":
            '1000 * histogram_quantile(0.95,'
            'sum by (le)(rate('
            'aiops_http_request_duration_seconds_bucket'
            '{job="aiops-api"}[2m])))',

        "process_cpu_cores":
            'sum(rate(process_cpu_seconds_total'
            '{job="aiops-api"}[2m]))',

        "process_memory_bytes":
            'sum(process_resident_memory_bytes'
            '{job="aiops-api"})',
    }

    rows = {}

    for name, query in expressions.items():
        data = prometheus_query(
            "/api/v1/query_range",
            {
                "query": query,
                "start": start,
                "end": end,
                "step": 30,
            },
        )

        series = data["result"]

        assert len(series) <= 1, name

        for item in series:
            for timestamp, value in item["values"]:
                row = rows.setdefault(timestamp, {
                    "timestamp_utc":
                        datetime.fromtimestamp(
                            timestamp, timezone.utc
                        ).isoformat()
                })

                number = float(value)

                row[name] = (
                    number if math.isfinite(number)
                    else None
                )

        print("Prometheus query completed:", name)

    ordered = [
        rows[timestamp]
        for timestamp in sorted(rows)
    ]

    assert ordered

    write_csv(
        "prometheus_samples.csv",
        ordered,
        ["timestamp_utc", *expressions],
    )

    return {
        "samples": len(ordered),
        "requested_window_hours": 4,
        "sample_interval_seconds": 30,
        "query_count": len(expressions),
        "missing_values_preserved": True,
    }


def export_recovery():
    folder = ROOT / "docs/evidence"

    r = json.loads(
        (folder / "phase-f-database-recovery.json")
        .read_text()
    )

    assert r["status"] == "PASS"

    row = {
        "test_id": "DR-01",
        "timestamp_utc": r["started_at_utc"],
        "records_backed_up": r["source_before"]["row_count"],
        "records_restored": r["restored"]["row_count"],
        "backup_size_bytes": r["backup_size_bytes"],
        "backup_seconds": r["backup_seconds"],
        "restore_seconds": r["restore_seconds"],
        "verified_recovery_seconds":
            r["verified_recovery_seconds"],
        "integrity_verified": r["all_records_restored"],
        "status": r["status"],
    }

    write_csv("database_recovery.csv", [row], list(row))


def main():
    OUT.mkdir(parents=True, exist_ok=True)

    report = {
        "exported_at_utc":
            datetime.now(timezone.utc).isoformat(),
        "predictions": export_predictions(),
        "monitoring": export_prometheus(),
    }

    export_recovery()

    report["status"] = "PASS"

    path = ROOT / "docs/evidence/phase-g-data-export.json"

    path.write_text(json.dumps(report, indent=2) + "\n")

    print("\n=== DATA EXPORT SUMMARY ===")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
