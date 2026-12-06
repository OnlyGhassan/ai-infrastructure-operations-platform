import json

from datetime import datetime, timezone
from pathlib import Path

from kubernetes_smoke import kubectl, get_json

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs/evidence/phase-f-runtime.json"

CLIENT = r'''
import json
import os
import tempfile
from pathlib import Path

import psycopg

status = dict(
    line.split(":", 1)
    for line in Path("/proc/self/status").read_text().splitlines()
    if ":" in line
)

root_options = next(
    line.split()[5].split(",")
    for line in Path("/proc/self/mountinfo").read_text().splitlines()
    if line.split()[4] == "/"
)

with tempfile.TemporaryFile(dir="/tmp") as f:
    f.write(b"runtime-security-test")
    f.seek(0)
    temp_ok = f.read() == b"runtime-security-test"

checks = {
    "uid": os.getuid(),
    "gid": os.getgid(),
    "effective_capabilities": status["CapEff"].strip(),
    "no_new_privileges": status["NoNewPrivs"].strip(),
    "seccomp_mode": status["Seccomp"].strip(),
    "root_filesystem_readonly": "ro" in root_options,
    "temporary_storage_writable": temp_ok,
    "serviceaccount_token_absent": not Path(
        "/var/run/secrets/kubernetes.io/serviceaccount/token"
    ).exists(),
}

def connect():
    return psycopg.connect(
        host=os.environ["PGHOST"],
        port=os.environ["PGPORT"],
        dbname=os.environ["PGDATABASE"],
        user=os.environ["PGUSER"],
        password=os.environ["PGPASSWORD"],
        connect_timeout=3,
    )

with connect() as conn:
    row = conn.execute(
        "SELECT current_user, count(*) FROM predictions"
    ).fetchone()

    checks["database_user"] = row[0]
    checks["database_read_allowed"] = row[1] >= 0

    privileges = conn.execute("""
        SELECT
            has_table_privilege(current_user, 'predictions', 'INSERT'),
            has_table_privilege(current_user, 'predictions', 'TRUNCATE')
    """).fetchone()

    checks["database_insert_privilege"] = privileges[0]
    checks["database_truncate_denied"] = not privileges[1]

# Statements target zero rows even if permissions are unexpectedly granted.
for name, query in [
    ("database_update_denied",
     "UPDATE predictions SET processing_ms = processing_ms WHERE false"),
    ("database_delete_denied",
     "DELETE FROM predictions WHERE false"),
]:
    try:
        with connect() as conn:
            conn.execute(query)
            conn.rollback()
        checks[name] = False

    except psycopg.errors.InsufficientPrivilege:
        checks[name] = True

print(json.dumps(checks))
'''


def main(report):
    pods = get_json(
        "get", "pods", "-l", "app=aiops-api"
    )["items"]

    ready = [
        p for p in pods
        if not p["metadata"].get("deletionTimestamp")
        and any(
            c["type"] == "Ready" and c["status"] == "True"
            for c in p["status"].get("conditions", [])
        )
    ]

    assert len(ready) == 2

    for pod in ready:
        name = pod["metadata"]["name"]

        result = json.loads(kubectl(
            "exec", name, "--", "python", "-c", CLIENT
        ))

        report["replicas"].append({
            "pod": name,
            "checks": result,
        })

        assert result["uid"] == 10001
        assert result["gid"] == 10001
        assert int(result["effective_capabilities"], 16) == 0
        assert result["no_new_privileges"] == "1"
        assert result["seccomp_mode"] == "2"
        assert result["root_filesystem_readonly"]
        assert result["temporary_storage_writable"]
        assert result["serviceaccount_token_absent"]

        assert result["database_user"] == "aiops_app"
        assert result["database_read_allowed"]
        assert result["database_insert_privilege"]
        assert result["database_truncate_denied"]
        assert result["database_update_denied"]
        assert result["database_delete_denied"]

        print(f"[PASS] Runtime security: {name}")
        print(json.dumps(result, indent=2))

    report["status"] = "PASS"


if __name__ == "__main__":
    report = {
        "test_id": "SEC-02",
        "timestamp_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "status": "FAIL",
        "replicas": [],
    }

    try:
        main(report)
    finally:
        EVIDENCE.write_text(
            json.dumps(report, indent=2) + "\n"
        )

        print("\n=== RUNTIME SECURITY SUMMARY ===")
        print("Replicas checked:", len(report["replicas"]))
        print("Status:", report["status"])
        print("Evidence:", EVIDENCE.relative_to(ROOT))
