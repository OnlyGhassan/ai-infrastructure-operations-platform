import hashlib
import json
import subprocess
import time

from datetime import datetime, timezone
from pathlib import Path

from kubernetes_smoke import (
    kubectl,
    get_json,
    sql,
    request_from_pod,
)

ROOT = Path(__file__).resolve().parents[1]

EVIDENCE = (
    ROOT / "docs/evidence/phase-c-persistence.json"
)


def snapshot():
    rows = json.loads(sql("""
        SELECT COALESCE(
            json_agg(row_to_json(p) ORDER BY p.request_id),
            '[]'::json
        )
        FROM predictions p;
    """))

    encoded = json.dumps(
        rows,
        sort_keys=True,
        separators=(",", ":"),
    ).encode()

    return {
        "count": len(rows),
        "sha256": hashlib.sha256(encoded).hexdigest(),
        "request_ids": [
            row["request_id"] for row in rows
        ],
    }


def storage_identity():
    pvc = get_json(
        "get", "pvc", "pgdata-postgres-0"
    )

    return {
        "uid": pvc["metadata"]["uid"],
        "volume": pvc["spec"]["volumeName"],
        "phase": pvc["status"]["phase"],
    }


def main(report):
    smoke = json.loads(
        (ROOT / "docs/evidence/phase-c-smoke.json")
        .read_text()
    )

    assert smoke["passed"] == 9
    assert smoke["execution_error"] is None

    print("\n=== BEFORE POD REPLACEMENT ===")

    before = snapshot()
    storage_before = storage_identity()

    old_uid = get_json(
        "get", "pod", "postgres-0"
    )["metadata"]["uid"]

    assert before["count"] >= 2
    assert storage_before["phase"] == "Bound"

    report["before"] = before
    report["storage_before"] = storage_before
    report["old_pod_uid"] = old_uid

    print("Existing records:", before["count"])
    print("Data checksum:", before["sha256"])
    print("Pod UID:", old_uid)
    print("PVC:", storage_before)

    print("\n=== DELETE DATABASE POD ===")

    started = time.monotonic()

    print(kubectl(
        "delete", "pod", "postgres-0",
        "--wait=true", "--timeout=120s",
    ))

    print("\n=== WAIT FOR REPLACEMENT ===")

    deadline = time.monotonic() + 120

    while time.monotonic() < deadline:
        try:
            pod = get_json(
                "get", "pod", "postgres-0"
            )

            new_uid = pod["metadata"]["uid"]

            ready = any(
                condition["type"] == "Ready"
                and condition["status"] == "True"
                for condition in pod["status"].get(
                    "conditions", []
                )
            )

            if new_uid != old_uid and ready:
                break

        except subprocess.CalledProcessError:
            pass

        time.sleep(2)

    else:
        raise RuntimeError(
            "Replacement Pod did not become ready"
        )

    recovery_seconds = time.monotonic() - started

    report["new_pod_uid"] = new_uid
    report["pod_replacement_seconds"] = recovery_seconds

    print("New Pod UID:", new_uid)
    print("Replacement ready:", round(recovery_seconds, 3))
    print("[PASS] StatefulSet replaced database Pod")

    print("\n=== VERIFY PERSISTENT DATA ===")

    after = snapshot()
    storage_after = storage_identity()

    report["after"] = after
    report["storage_after"] = storage_after

    assert storage_after == storage_before
    print("[PASS] Same PVC and persistent volume")

    assert after == before
    print("[PASS] Existing database records unchanged")
    print("Records:", after["count"])
    print("Data checksum:", after["sha256"])

    print("\n=== WAIT FOR API RECOVERY ===")

    print(kubectl(
        "rollout", "status",
        "deployment/aiops-api",
        "--timeout=120s",
    ))

    pods = get_json(
        "get", "pods", "-l", "app=aiops-api"
    )["items"]

    client = pods[0]["metadata"]["name"]

    deadline = time.monotonic() + 120

    while time.monotonic() < deadline:
        try:
            response = request_from_pod(
                client,
                "http://aiops-api:8000/health/ready",
            )

            if response["status"] == "ready":
                break

        except subprocess.CalledProcessError:
            pass

        time.sleep(2)

    else:
        raise RuntimeError("API readiness did not recover")

    report["service_recovery_seconds"] = (
        time.monotonic() - started
    )

    payload = {
        "product_type": "M",
        "air_temperature_k": 300.0,
        "process_temperature_k": 310.0,
        "rotational_speed_rpm": 1500,
        "torque_nm": 40.0,
        "tool_wear_min": 100,
    }

    response = request_from_pod(
        client,
        "http://aiops-api:8000/predict",
        payload,
    )

    final = snapshot()

    assert final["count"] == before["count"] + 1

    assert response["request_id"] in final["request_ids"]

    assert set(before["request_ids"]).issubset(
        final["request_ids"]
    )

    report["recovery_prediction"] = response
    report["final_record_count"] = final["count"]

    print("[PASS] New prediction persisted after recovery")
    print("Recovery prediction:", response)
    print("Final records:", final["count"])


if __name__ == "__main__":
    report = {
        "test_id": "K8S-02",
        "environment": "kind-aiops-local",
        "started_at_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "status": "FAIL",
    }

    try:
        main(report)
        report["status"] = "PASS"

    except Exception as exc:
        report["execution_error"] = type(exc).__name__
        raise

    finally:
        report["finished_at_utc"] = datetime.now(
            timezone.utc
        ).isoformat()

        EVIDENCE.parent.mkdir(
            parents=True, exist_ok=True
        )

        EVIDENCE.write_text(
            json.dumps(report, indent=2) + "\n"
        )

        print("\n=== PERSISTENCE TEST SUMMARY ===")
        print("Status:", report["status"])
        print("Evidence:", EVIDENCE.relative_to(ROOT))
