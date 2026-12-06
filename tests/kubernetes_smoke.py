import hashlib
import json
import math
import subprocess

from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

import joblib
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]

KUBE = [
    "kubectl",
    "--kubeconfig", str(ROOT / ".local/kubeconfig"),
    "--context", "kind-aiops-local",
    "-n", "aiops",
]

EVIDENCE = (
    ROOT / "docs/evidence/phase-c-smoke.json"
)

FEATURE_MAPPING = {
    "product_type": "Type",
    "air_temperature_k": "Air temperature [K]",
    "process_temperature_k": "Process temperature [K]",
    "rotational_speed_rpm": "Rotational speed [rpm]",
    "torque_nm": "Torque [Nm]",
    "tool_wear_min": "Tool wear [min]",
}

results = []


def kubectl(*args, timeout=60):
    return subprocess.check_output(
        KUBE + list(args),
        cwd=ROOT,
        text=True,
        timeout=timeout,
    ).strip()


def get_json(*args):
    return json.loads(
        kubectl(*args, "-o", "json")
    )


def check(test_id, description, condition, observed):
    record = {
        "id": test_id,
        "description": description,
        "status": "PASS" if condition else "FAIL",
        "observed": observed,
        "timestamp_utc": datetime.now(
            timezone.utc
        ).isoformat(),
    }

    results.append(record)

    print(
        f"[{record['status']}] "
        f"{test_id}: {description} — {observed}",
        flush=True,
    )

    if not condition:
        raise AssertionError(description)


HTTP_CLIENT = """
import json
import sys
import urllib.request

url = sys.argv[1]
payload = json.loads(sys.argv[2])

request = urllib.request.Request(
    url,
    data=(
        json.dumps(payload).encode()
        if payload is not None else None
    ),
    headers={"Content-Type": "application/json"},
    method="POST" if payload is not None else "GET",
)

with urllib.request.urlopen(request, timeout=15) as response:
    print(response.read().decode())
"""


def request_from_pod(pod, url, payload=None):
    return json.loads(
        kubectl(
            "exec", pod, "--",
            "python", "-c", HTTP_CLIENT,
            url, json.dumps(payload),
        )
    )


def sql(query):
    return kubectl(
        "exec", "postgres-0", "--",
        "psql", "-X", "-qAt",
        "-v", "ON_ERROR_STOP=1",
        "-U", "aiops_admin",
        "-d", "aiops",
        "-c", query,
    )


def main():
    metadata = json.loads(
        (ROOT / "artifacts/model_metadata.json").read_text()
    )

    model_path = ROOT / "artifacts/model.joblib"

    assert hashlib.sha256(
        model_path.read_bytes()
    ).hexdigest() == metadata["model_sha256"]

    model = joblib.load(model_path)

    if "model__n_jobs" in model.get_params():
        model.set_params(model__n_jobs=1)

    deployment = get_json(
        "get", "deployment", "aiops-api"
    )

    ready = deployment["status"].get(
        "readyReplicas", 0
    )

    check(
        "C-01",
        "Two ready inference replicas",
        ready == 2,
        {"ready_replicas": ready},
    )

    pods = get_json(
        "get", "pods", "-l", "app=aiops-api"
    )["items"]

    names = [
        pod["metadata"]["name"]
        for pod in pods
    ]

    assert len(names) == 2

    slices = get_json(
        "get", "endpointslices",
        "-l", "kubernetes.io/service-name=aiops-api",
    )

    endpoints = {
        endpoint.get("targetRef", {}).get("name")
        for item in slices["items"]
        for endpoint in item["endpoints"]
        if endpoint["conditions"].get("ready") is True
    }

    check(
        "C-02",
        "Both API Pods are ready Service endpoints",
        endpoints == set(names),
        sorted(endpoints),
    )

    pvc = get_json(
        "get", "pvc", "pgdata-postgres-0"
    )

    check(
        "C-03",
        "PostgreSQL persistent volume bound",
        pvc["status"]["phase"] == "Bound",
        {
            "phase": pvc["status"]["phase"],
            "volume": pvc["spec"]["volumeName"],
            "capacity": pvc["status"]["capacity"],
        },
    )

    for index, pod in enumerate(names, 1):
        ready_response = request_from_pod(
            pod,
            "http://127.0.0.1:8000/health/ready",
        )

        version = request_from_pod(
            pod,
            "http://127.0.0.1:8000/version",
        )

        uid = kubectl(
            "exec", pod, "--", "id", "-u"
        )

        check(
            f"C-04-{index}",
            "Replica readiness, model and non-root UID",
            ready_response["status"] == "ready"
            and version["model_version"]
            == metadata["model_version"]
            and uid == "10001",
            {
                "pod": pod,
                "model_version": version["model_version"],
                "uid": uid,
            },
        )

    samples = pd.read_csv(
        ROOT / "analytics/exports/heldout_predictions.csv"
    )

    before = int(
        sql("SELECT count(*) FROM predictions;")
    )

    threshold = metadata[
        "classification_threshold"
    ]

    service_url = "http://aiops-api:8000/predict"

    prediction_records = []

    for expected_class in (0, 1):
        sample = samples[
            samples["predicted_failure"] == expected_class
        ].iloc[0]

        payload = {
            "product_type": str(sample["Type"]),
            "air_temperature_k": float(
                sample["Air temperature [K]"]
            ),
            "process_temperature_k": float(
                sample["Process temperature [K]"]
            ),
            "rotational_speed_rpm": int(
                sample["Rotational speed [rpm]"]
            ),
            "torque_nm": float(sample["Torque [Nm]"]),
            "tool_wear_min": int(sample["Tool wear [min]"]),
        }

        frame = pd.DataFrame([{
            target: payload[source]
            for source, target in FEATURE_MAPPING.items()
        }])

        expected_score = float(
            model.predict_proba(frame)[0, 1]
        )

        response = request_from_pod(
            names[0],
            service_url,
            payload,
        )

        check(
            f"C-05-{expected_class}",
            "Prediction through Kubernetes Service",
            response["predicted_failure"] == expected_class
            and int(expected_score >= threshold)
            == expected_class
            and response["model_version"]
            == metadata["model_version"]
            and response["classification_threshold"]
            == threshold
            and math.isclose(
                response["failure_score"],
                expected_score,
                rel_tol=0,
                abs_tol=1e-10,
            ),
            response,
        )

        request_id = str(
            UUID(response["request_id"])
        )

        stored = json.loads(sql(f"""
            SELECT row_to_json(p)
            FROM predictions p
            WHERE request_id = '{request_id}';
        """))

        assert stored["input_features"] == payload

        assert stored["model_version"] == (
            response["model_version"]
        )

        assert stored["predicted_failure"] == (
            response["predicted_failure"]
        )

        assert math.isclose(
            stored["failure_score"],
            response["failure_score"],
            rel_tol=0,
            abs_tol=1e-10,
        )

        prediction_records.append(request_id)

    after = int(
        sql("SELECT count(*) FROM predictions;")
    )

    check(
        "C-06",
        "PostgreSQL record integrity",
        after == before + 2,
        {
            "before": before,
            "after": after,
            "request_ids": prediction_records,
        },
    )

    resources = deployment["spec"]["template"][
        "spec"
    ]["containers"][0]["resources"]

    check(
        "C-07",
        "Explicit resource requests and limits",
        all(
            key in resources.get(section, {})
            for section in ("requests", "limits")
            for key in ("cpu", "memory")
        ),
        resources,
    )


if __name__ == "__main__":
    started = datetime.now(timezone.utc)
    error = None

    try:
        main()
    except Exception as exc:
        error = type(exc).__name__
        raise
    finally:
        report = {
            "environment": "kind-aiops-local",
            "namespace": "aiops",
            "started_at_utc": started.isoformat(),
            "finished_at_utc": datetime.now(
                timezone.utc
            ).isoformat(),
            "planned_checks": 9,
            "passed": sum(
                r["status"] == "PASS"
                for r in results
            ),
            "failed": sum(
                r["status"] == "FAIL"
                for r in results
            ),
            "execution_error": error,
            "results": results,
        }

        EVIDENCE.parent.mkdir(
            parents=True, exist_ok=True
        )

        EVIDENCE.write_text(
            json.dumps(report, indent=2) + "\n"
        )

        print("\n=== KUBERNETES SMOKE TEST SUMMARY ===")
        print(f"Passed: {report['passed']}/9")
        print(f"Failed: {report['failed']}")
        print(f"Execution error: {error}")
        print(f"Evidence: {EVIDENCE.relative_to(ROOT)}")
