import json
import subprocess
import time

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from kubernetes_smoke import KUBE, kubectl, get_json, sql

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs/evidence/phase-e-operations.json"

DEPLOYMENT = "aiops-api"
GOOD_IMAGE = "aiops-inference:v1"


def utc():
    return datetime.now(timezone.utc).isoformat()


def wait_until(fn, timeout=60, interval=2):
    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:
        value = fn()

        if value:
            return value

        time.sleep(interval)

    raise TimeoutError("Condition not reached")


def deployment():
    return get_json("get", "deployment", DEPLOYMENT)


def pods():
    return get_json(
        "get", "pods", "-l", "app=aiops-api"
    )["items"]


def ready_pods():
    return [
        p for p in pods()
        if not p["metadata"].get("deletionTimestamp")
        and any(
            c["type"] == "Ready"
            and c["status"] == "True"
            for c in p["status"].get("conditions", [])
        )
    ]


def current_image():
    return deployment()["spec"]["template"]["spec"][
        "containers"
    ][0]["image"]


def count_rows():
    return int(sql("SELECT count(*) FROM predictions;"))


def start_probe():
    manifest = {
        "apiVersion": "batch/v1",
        "kind": "Job",
        "metadata": {
            "generateName": "aiops-ops-probe-",
            "namespace": "aiops",
        },
        "spec": {
            "backoffLimit": 0,
            "activeDeadlineSeconds": 150,
            "template": {
                "metadata": {
                    "labels": {
                        "app": "aiops-ops-probe"
                    }
                },
                "spec": {
                    "restartPolicy": "Never",
                    "automountServiceAccountToken": False,
                    "securityContext": {
                        "runAsNonRoot": True,
                        "runAsUser": 10001,
                        "runAsGroup": 10001,
                        "seccompProfile": {
                            "type": "RuntimeDefault"
                        },
                    },
                    "containers": [{
                        "name": "probe",
                        "image": GOOD_IMAGE,
                        "imagePullPolicy": "Never",
                        "command": [
                            "python", "-u", "-c",
                            (ROOT / "scripts/ops_probe.py")
                            .read_text(),
                        ],
                        "resources": {
                            "requests": {
                                "cpu": "25m",
                                "memory": "32Mi",
                            },
                            "limits": {
                                "cpu": "500m",
                                "memory": "128Mi",
                            },
                        },
                        "securityContext": {
                            "allowPrivilegeEscalation": False,
                            "readOnlyRootFilesystem": True,
                            "capabilities": {
                                "drop": ["ALL"]
                            },
                        },
                    }],
                },
            },
        },
    }

    return subprocess.check_output(
        KUBE + [
            "create", "-f", "-",
            "-o", "jsonpath={.metadata.name}",
        ],
        input=json.dumps(manifest),
        text=True,
        timeout=30,
    ).strip()


def probe_rows(job):
    try:
        output = kubectl("logs", "job/" + job)
    except subprocess.CalledProcessError:
        return []

    return [
        json.loads(line)
        for line in output.splitlines()
        if line.strip()
    ]


def successes(job):
    return sum(
        row["status"] == "200"
        for row in probe_rows(job)
    )


def finish_probe(job):
    kubectl(
        "wait", "--for=condition=complete",
        "job/" + job, "--timeout=150s", timeout=165,
    )

    rows = probe_rows(job)
    counts = Counter(r["status"] for r in rows)

    assert rows

    return {
        "requests": len(rows),
        "successful_requests": counts["200"],
        "failed_requests": len(rows) - counts["200"],
        "status_counts": dict(counts),
        "success_rate": counts["200"] / len(rows),
        "request_results": rows,
    }


def stop_probe(job):
    kubectl(
        "delete", "job", job,
        "--ignore-not-found=true",
        "--timeout=30s",
    )


def pod_failure(report):
    assert len(ready_pods()) == 2

    before = count_rows()
    original = ready_pods()

    victim = original[0]["metadata"]

    original_uids = {
        p["metadata"]["uid"] for p in original
    }

    job = start_probe()
    report["probe_job"] = job

    completed = False

    try:
        wait_until(lambda: successes(job) >= 5)

        report["successful_requests_before_action"] = (
            successes(job)
        )

        report["action_at_utc"] = utc()

        started = time.monotonic()

        print("Deleting API Pod:", victim["name"])

        kubectl(
            "delete", "pod", victim["name"],
            "--wait=false",
        )

        def replacement_ready():
            ready = ready_pods()

            new = [
                p for p in ready
                if p["metadata"]["uid"] not in original_uids
            ]

            survivor = any(
                p["metadata"]["uid"] in original_uids
                and p["metadata"]["uid"] != victim["uid"]
                for p in ready
            )

            if len(ready) == 2 and new and survivor:
                return new[0]["metadata"]

            return None

        replacement = wait_until(replacement_ready)

        recovery = time.monotonic() - started

        report.update({
            "deleted_pod": victim["name"],
            "deleted_pod_uid": victim["uid"],
            "replacement_pod": replacement["name"],
            "replacement_pod_uid": replacement["uid"],
            "replacement_ready_seconds": recovery,
            "recovery_observed_at_utc": utc(),
        })

        observed = successes(job)

        wait_until(
            lambda: successes(job) >= observed + 3,
            timeout=30,
        )

        report["traffic"] = finish_probe(job)
        completed = True

        report["database_rows_added"] = count_rows() - before

        report["database_count_matches_successes"] = (
            report["database_rows_added"]
            == report["traffic"]["successful_requests"]
        )

        report["status"] = (
            "PASS"
            if report["database_count_matches_successes"]
            else "REVIEW"
        )

        print(
            "Replacement ready:",
            round(recovery, 3), "seconds"
        )

        print("Pod failure experiment:", report["status"])

    finally:
        if not completed:
            stop_probe(job)


def rollback_experiment(report):
    assert len(ready_pods()) == 2
    assert current_image() == GOOD_IMAGE

    before = count_rows()

    original = deployment()

    revision = original["metadata"]["annotations"][
        "deployment.kubernetes.io/revision"
    ]

    bad_image = (
        "aiops-inference:invalid-"
        + datetime.now(timezone.utc).strftime("%H%M%S")
    )

    report["original_revision"] = revision
    report["original_image"] = GOOD_IMAGE
    report["faulty_image"] = bad_image

    job = start_probe()
    report["probe_job"] = job

    completed = False

    try:
        wait_until(lambda: successes(job) >= 5)

        report["successful_requests_before_action"] = (
            successes(job)
        )

        report["action_at_utc"] = utc()
        started = time.monotonic()

        try:
            print("Introducing faulty image:", bad_image)

            kubectl(
                "set", "image",
                "deployment/" + DEPLOYMENT,
                "api=" + bad_image,
            )

            def detect_failure():
                for p in pods():
                    for c in p["status"].get(
                        "containerStatuses", []
                    ):
                        waiting = c.get(
                            "state", {}
                        ).get("waiting", {})

                        if (
                            c.get("image") == bad_image
                            and waiting.get("reason") in (
                                "ErrImageNeverPull",
                                "ErrImagePull",
                                "ImagePullBackOff",
                            )
                        ):
                            return {
                                "pod": p["metadata"]["name"],
                                "reason": waiting["reason"],
                                "message": waiting.get("message"),
                            }

                return None

            failure = wait_until(detect_failure, timeout=45)

            report["diagnosis"] = failure

            report["detection_seconds"] = (
                time.monotonic() - started
            )

            report["ready_replicas_at_detection"] = len(
                ready_pods()
            )

            print("Fault detected:", failure)

            assert len(ready_pods()) >= 2

        finally:
            if current_image() != GOOD_IMAGE:
                rollback_started = time.monotonic()

                print("Rolling back to revision:", revision)

                kubectl(
                    "rollout", "undo",
                    "deployment/" + DEPLOYMENT,
                    "--to-revision=" + revision,
                )

                kubectl(
                    "rollout", "status",
                    "deployment/" + DEPLOYMENT,
                    "--timeout=90s", timeout=105,
                )

                assert current_image() == GOOD_IMAGE

                wait_until(
                    lambda: len(ready_pods()) == 2
                )

                report["rollback_seconds"] = (
                    time.monotonic() - rollback_started
                )

        observed = successes(job)

        wait_until(
            lambda: successes(job) >= observed + 3,
            timeout=30,
        )

        report["traffic"] = finish_probe(job)
        completed = True

        report["database_rows_added"] = count_rows() - before

        report["database_count_matches_successes"] = (
            report["database_rows_added"]
            == report["traffic"]["successful_requests"]
        )

        report["final_image"] = current_image()
        report["final_ready_replicas"] = len(ready_pods())

        report["status"] = (
            "PASS"
            if (
                report["database_count_matches_successes"]
                and report["final_image"] == GOOD_IMAGE
                and report["final_ready_replicas"] == 2
            )
            else "REVIEW"
        )

        print("Rollback experiment:", report["status"])

    finally:
        if not completed:
            stop_probe(job)


def main():
    report = {
        "environment": "kind-aiops-local",
        "started_at_utc": utc(),
        "experiments": {},
        "status": "FAIL",
    }

    try:
        for test_id, experiment in [
            ("OPS-02", pod_failure),
            ("OPS-03", rollback_experiment),
        ]:
            print("\n===", test_id, "===", flush=True)

            item = {"status": "FAIL"}
            report["experiments"][test_id] = item

            experiment(item)

            if item["status"] != "PASS":
                raise RuntimeError(test_id + " requires review")

        report["status"] = "PASS"

    except Exception as exc:
        report["execution_error"] = type(exc).__name__
        raise

    finally:
        report["finished_at_utc"] = utc()

        EVIDENCE.parent.mkdir(
            parents=True, exist_ok=True
        )

        EVIDENCE.write_text(
            json.dumps(report, indent=2) + "\n"
        )

        # Keep detailed request records in evidence,
        # but omit them from the terminal summary.
        summary = json.loads(json.dumps(report))

        for item in summary["experiments"].values():
            item.get("traffic", {}).pop(
                "request_results", None
            )

        print("\n=== OPERATIONS EXPERIMENT SUMMARY ===")
        print(json.dumps(summary, indent=2))
        print("Evidence:", EVIDENCE.relative_to(ROOT))


if __name__ == "__main__":
    main()
