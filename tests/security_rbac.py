import json
import subprocess

from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

KUBE = [
    "kubectl",
    "--kubeconfig", str(ROOT / ".local/kubeconfig"),
    "--context", "kind-aiops-local",
]

EVIDENCE = ROOT / "docs/evidence/phase-f-rbac.json"


def identity(namespace, account):
    return [
        "--as", f"system:serviceaccount:{namespace}:{account}",
        "--as-group", "system:authenticated",
        "--as-group", "system:serviceaccounts",
        "--as-group", f"system:serviceaccounts:{namespace}",
    ]


def run(account_ns, account, target_ns, args):
    return subprocess.run(
        KUBE
        + identity(account_ns, account)
        + ["-n", target_ns]
        + args,
        capture_output=True,
        text=True,
        timeout=30,
    )


def main(report):
    cases = [
        ("observer", "aiops", "list", "pods", True),
        ("observer", "aiops", "get", "pods/log", True),
        ("observer", "aiops", "get", "deployments", True),
        ("observer", "aiops", "get", "statefulsets", True),
        ("observer", "aiops", "list", "horizontalpodautoscalers", True),
        ("observer", "aiops", "list", "persistentvolumeclaims", True),

        ("observer", "aiops", "get", "secrets", False),
        ("observer", "aiops", "list", "secrets", False),
        ("observer", "aiops", "delete", "pods", False),
        ("observer", "aiops", "patch", "deployments", False),
        ("observer", "aiops", "create", "pods/exec", False),
        ("observer", "aiops", "create", "rolebindings", False),
        ("observer", "monitoring", "list", "pods", False),

        ("api", "aiops", "list", "pods", False),
        ("api", "aiops", "get", "secrets", False),
        ("api", "aiops", "patch", "deployments", False),
    ]

    for suffix, ns, verb, resource, expected in cases:
        account = "aiops-" + suffix

        result = run(
            "aiops", account, ns,
            ["auth", "can-i", verb, resource]
        )

        actual = result.stdout.strip()

        passed = (
            actual == ("yes" if expected else "no")
            and result.returncode == (0 if expected else 1)
        )

        item = {
            "account": account,
            "namespace": ns,
            "verb": verb,
            "resource": resource,
            "expected_allowed": expected,
            "actual": actual,
            "status": "PASS" if passed else "FAIL",
        }

        report["checks"].append(item)

        print(
            f"[{item['status']}] {account}: "
            f"{verb} {resource} in {ns} -> {actual}"
        )

        assert passed, result.stderr

    # Verify actual requests, not only permission predictions.
    allowed = run(
        "aiops", "aiops-observer", "aiops",
        ["get", "pods", "-o", "name"]
    )

    assert allowed.returncode == 0
    assert allowed.stdout.strip()

    report["actual_pod_listing"] = "PASS"

    denied = run(
        "aiops", "aiops-observer", "aiops",
        ["get", "secrets", "-o", "name"]
    )

    assert denied.returncode != 0
    assert "forbidden" in denied.stderr.lower()

    report["actual_secret_access_denied"] = "PASS"

    print("[PASS] Actual authorized Pod listing")
    print("[PASS] Actual forbidden Secret access")

    report["status"] = "PASS"


if __name__ == "__main__":
    report = {
        "test_id": "SEC-01",
        "timestamp_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "status": "FAIL",
        "checks": [],
    }

    try:
        main(report)
    finally:
        EVIDENCE.write_text(
            json.dumps(report, indent=2) + "\n"
        )

        print("\n=== RBAC SUMMARY ===")
        print("Permission checks:", len(report["checks"]))
        print("Status:", report["status"])
        print("Evidence:", EVIDENCE.relative_to(ROOT))
