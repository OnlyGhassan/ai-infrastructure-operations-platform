import json
import subprocess
import time

from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs/evidence/phase-e-grafana-stability.json"

KUBE = [
    "kubectl",
    "--kubeconfig", str(ROOT / ".local/kubeconfig"),
    "--context", "kind-aiops-local",
    "-n", "monitoring",
]

DURATION = 360
INTERVAL = 15


def utc():
    return datetime.now(timezone.utc).isoformat()


def kubectl(*args):
    return subprocess.check_output(
        KUBE + list(args),
        text=True,
        timeout=30,
    ).strip()


def running_pod():
    data = json.loads(kubectl(
        "get", "pods",
        "-l", "app=grafana",
        "--field-selector=status.phase=Running",
        "-o", "json",
    ))

    active = [
        p for p in data["items"]
        if not p["metadata"].get("deletionTimestamp")
    ]

    assert len(active) == 1, (
        "Expected exactly one active Grafana Pod"
    )

    p = active[0]

    ready = any(
        c["type"] == "Ready" and c["status"] == "True"
        for c in p["status"].get("conditions", [])
    )

    return {
        "name": p["metadata"]["name"],
        "uid": p["metadata"]["uid"],
        "ready": ready,
        "restart_count": sum(
            c["restartCount"]
            for c in p["status"].get("containerStatuses", [])
        ),
    }


def disk_usage(pod):
    output = kubectl(
        "exec", pod, "--",
        "du", "-sm", "/var/lib/grafana"
    )

    return int(output.split()[0])


def main(report):
    initial = running_pod()
    assert initial["ready"]

    report["initial_pod"] = initial

    report["initial_data_usage_mib"] = disk_usage(
        initial["name"]
    )

    started = time.monotonic()

    while True:
        current = running_pod()
        elapsed = time.monotonic() - started

        sample = {
            "timestamp_utc": utc(),
            "elapsed_seconds": round(elapsed, 3),
            **current,
        }

        report["samples"].append(sample)

        print(
            f"{elapsed:6.1f}s | "
            f"Pod={current['name']} | "
            f"Ready={current['ready']} | "
            f"Restarts={current['restart_count']}",
            flush=True,
        )

        assert current["uid"] == initial["uid"], (
            "Grafana Pod was unexpectedly replaced"
        )

        assert current["ready"], (
            "Grafana readiness was lost"
        )

        assert (
            current["restart_count"]
            == initial["restart_count"]
        ), "Grafana container restarted"

        if elapsed >= DURATION:
            break

        time.sleep(INTERVAL)

    report["final_pod"] = current

    report["final_data_usage_mib"] = disk_usage(
        current["name"]
    )

    report["observation_seconds"] = (
        time.monotonic() - started
    )

    report["status"] = "PASS"


if __name__ == "__main__":
    report = {
        "incident_id": "INC-004",
        "started_at_utc": utc(),
        "status": "FAIL",
        "samples": [],
    }

    try:
        main(report)

    except Exception as exc:
        report["execution_error"] = str(exc)
        raise

    finally:
        report["finished_at_utc"] = utc()

        EVIDENCE.parent.mkdir(
            parents=True, exist_ok=True
        )

        EVIDENCE.write_text(
            json.dumps(report, indent=2) + "\n"
        )

        summary = {
            k: v for k, v in report.items()
            if k != "samples"
        }

        summary["sample_count"] = len(
            report["samples"]
        )

        print("\n=== GRAFANA STABILITY SUMMARY ===")
        print(json.dumps(summary, indent=2))
        print("Evidence:", EVIDENCE.relative_to(ROOT))
