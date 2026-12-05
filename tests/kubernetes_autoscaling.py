import csv
import json
import subprocess
import time

from datetime import datetime, timezone
from pathlib import Path

from kubernetes_smoke import kubectl, get_json, sql


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs/evidence/phase-d-autoscaling.json"
EXPORT = ROOT / "analytics/exports/autoscaling_samples.csv"

samples = []


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def sample(phase, started, run_id):
    hpa = get_json("get", "hpa", "aiops-api")
    deploy = get_json("get", "deployment", "aiops-api")

    status = hpa["status"]

    cpu = next((
        metric["resource"]["current"].get(
            "averageUtilization"
        )
        for metric in status.get("currentMetrics", [])
        if metric.get("resource", {}).get("name") == "cpu"
    ), None)

    row = {
        "run_id": run_id,
        "timestamp_utc": utc_now(),
        "elapsed_seconds": round(
            time.monotonic() - started, 3
        ),
        "phase": phase,
        "cpu_utilization_percent": cpu,
        "current_replicas": status.get(
            "currentReplicas", 0
        ),
        "desired_replicas": status.get(
            "desiredReplicas", 0
        ),
        "ready_replicas": deploy["status"].get(
            "readyReplicas", 0
        ),
    }

    samples.append(row)

    print(
        f"[{phase:9}] "
        f"{row['elapsed_seconds']:6.1f}s | "
        f"CPU={cpu}% | "
        f"Current={row['current_replicas']} | "
        f"Desired={row['desired_replicas']} | "
        f"Ready={row['ready_replicas']}",
        flush=True,
    )

    return row


def row_count():
    return int(sql(
        "SELECT count(*) FROM predictions;"
    ))


def main(report):
    run_id = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )

    report["run_id"] = run_id

    started = time.monotonic()

    before = row_count()
    report["database_rows_before"] = before

    print("\n=== BASELINE ===", flush=True)

    for _ in range(3):
        baseline = sample("baseline", started, run_id)

        assert baseline["cpu_utilization_percent"] is not None
        assert baseline["ready_replicas"] == 2

        time.sleep(5)

    print("\n=== START LOAD JOB ===", flush=True)

    job = kubectl(
        "create", "-f",
        str(ROOT / "kubernetes/load-test-job.yaml"),
        "-o", "jsonpath={.metadata.name}",
    )

    report["job_name"] = job

    print("Job:", job, flush=True)

    load_started = time.monotonic()
    deadline = load_started + 240

    while time.monotonic() < deadline:
        sample("load", started, run_id)

        state = get_json("get", "job", job)["status"]

        if state.get("succeeded", 0) >= 1:
            break

        failed = any(
            condition["type"] == "Failed"
            and condition["status"] == "True"
            for condition in state.get("conditions", [])
        )

        if failed:
            raise RuntimeError("Load Job failed")

        time.sleep(10)

    else:
        raise RuntimeError("Load Job did not complete")

    load_result = json.loads(
        kubectl("logs", "job/" + job)
    )

    report["load_result"] = load_result

    print("\n=== LOAD RESULTS ===")
    print(json.dumps(load_result, indent=2))

    after = row_count()

    report["database_rows_after"] = after
    report["database_rows_added"] = after - before

    print("\n=== SCALE-DOWN OBSERVATION ===", flush=True)

    cooldown_started = time.monotonic()
    deadline = cooldown_started + 180

    scaled_down = False

    while time.monotonic() < deadline:
        current = sample("cooldown", started, run_id)

        if (
            current["ready_replicas"] == 2
            and current["current_replicas"] == 2
            and current["desired_replicas"] == 2
        ):
            scaled_down = True
            break

        time.sleep(10)

    peak_ready = max(
        r["ready_replicas"] for r in samples
    )

    peak_desired = max(
        r["desired_replicas"] for r in samples
    )

    report.update({
        "peak_ready_replicas": peak_ready,
        "peak_desired_replicas": peak_desired,
        "automatic_scale_up_observed": peak_ready > 2,
        "four_ready_replicas_observed": peak_ready == 4,
        "returned_to_two_replicas": scaled_down,
        "cooldown_observation_seconds": (
            time.monotonic() - cooldown_started
        ),
        "database_count_matches_successes": (
            after - before
            == load_result["successful_requests"]
        ),
    })

    report["status"] = (
        "PASS"
        if (
            peak_ready > 2
            and scaled_down
            and load_result["successful_requests"] > 0
            and report["database_count_matches_successes"]
        )
        else "REVIEW"
    )


if __name__ == "__main__":
    report = {
        "test_id": "K8S-03",
        "environment": "kind-aiops-local",
        "started_at_utc": utc_now(),
        "status": "FAIL",
    }

    try:
        main(report)

    except Exception as exc:
        report["execution_error"] = type(exc).__name__
        raise

    finally:
        report["finished_at_utc"] = utc_now()

        EVIDENCE.parent.mkdir(
            parents=True, exist_ok=True
        )

        EVIDENCE.write_text(
            json.dumps(report, indent=2) + "\n"
        )

        if samples:
            EXPORT.parent.mkdir(
                parents=True, exist_ok=True
            )

            new_file = (
                not EXPORT.exists()
                or EXPORT.stat().st_size == 0
            )

            with EXPORT.open("a", newline="") as f:
                writer = csv.DictWriter(
                    f, fieldnames=list(samples[0])
                )

                if new_file:
                    writer.writeheader()

                writer.writerows(samples)

        print("\n=== AUTOSCALING EXPERIMENT SUMMARY ===")
        print(json.dumps(report, indent=2))
        print("Evidence:", EVIDENCE.relative_to(ROOT))
        print("Samples:", EXPORT.relative_to(ROOT))
