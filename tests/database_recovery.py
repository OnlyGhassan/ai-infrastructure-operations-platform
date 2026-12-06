import hashlib
import json
import os
import subprocess
import time

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from kubernetes_smoke import KUBE

ROOT = Path(__file__).resolve().parents[1]
BACKUPS = ROOT / ".local/backups"
EVIDENCE = ROOT / "docs/evidence/phase-f-database-recovery.json"

SOURCE = "aiops"
ADMIN = "aiops_admin"
POD = "postgres-0"


def utc():
    return datetime.now(timezone.utc).isoformat()


def execute(*args, timeout=120):
    return subprocess.check_output(
        KUBE + ["exec", POD, "--"] + list(args),
        timeout=timeout,
    )


def snapshot(database):
    count = int(execute(
        "psql", "-X", "-qAt",
        "-v", "ON_ERROR_STOP=1",
        "-U", ADMIN,
        "-d", database,
        "-c", "SELECT count(*) FROM predictions;"
    ).strip())

    data = execute(
        "psql", "-X", "-qAt",
        "-v", "ON_ERROR_STOP=1",
        "-U", ADMIN,
        "-d", database,
        "-c",
        "COPY (SELECT * FROM predictions ORDER BY request_id) "
        "TO STDOUT WITH (FORMAT csv);"
    )

    return {
        "row_count": count,
        "data_sha256": hashlib.sha256(data).hexdigest(),
    }


def main(report):
    BACKUPS.mkdir(parents=True, exist_ok=True)

    stamp = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )

    archive = BACKUPS / f"aiops-{stamp}.dump"

    temporary_db = "aiops_restore_" + uuid4().hex[:12]

    assert temporary_db != SOURCE

    print("=== ORIGINAL DATABASE SNAPSHOT ===")

    report["source_before"] = snapshot(SOURCE)
    assert report["source_before"]["row_count"] > 0

    print(report["source_before"])

    print("\n=== CREATE BACKUP ===")

    started = time.monotonic()

    with archive.open("xb") as f:
        subprocess.run(
            KUBE + [
                "exec", POD, "--",
                "pg_dump",
                "-U", ADMIN,
                "-d", SOURCE,
                "-Fc",
            ],
            stdout=f,
            check=True,
            timeout=300,
        )

    report["backup_seconds"] = time.monotonic() - started

    report["backup_file"] = archive.relative_to(ROOT).as_posix()
    report["backup_size_bytes"] = archive.stat().st_size
    report["backup_sha256"] = hashlib.sha256(
        archive.read_bytes()
    ).hexdigest()

    assert report["backup_size_bytes"] > 0

    with archive.open("rb") as f:
        assert f.read(5) == b"PGDMP"

    print("Backup:", report["backup_file"])
    print("Size:", report["backup_size_bytes"], "bytes")
    print("SHA-256:", report["backup_sha256"])

    created = False

    try:
        print("\n=== CREATE SEPARATE RESTORE DATABASE ===")

        recovery_started = time.monotonic()

        execute(
            "createdb",
            "-U", ADMIN,
            "-T", "template0",
            temporary_db
        )

        created = True

        report["temporary_database"] = temporary_db

        print("\n=== RESTORE BACKUP ===")

        restore_started = time.monotonic()

        with archive.open("rb") as f:
            subprocess.run(
                KUBE + [
                    "exec", "-i", POD, "--",
                    "pg_restore",
                    "--exit-on-error",
                    "--no-owner",
                    "--no-privileges",
                    "-U", ADMIN,
                    "-d", temporary_db,
                ],
                stdin=f,
                check=True,
                timeout=300,
            )

        report["restore_seconds"] = (
            time.monotonic() - restore_started
        )

        print("\n=== VERIFY RESTORED RECORDS ===")

        report["restored"] = snapshot(temporary_db)
        report["source_after"] = snapshot(SOURCE)

        assert (
            report["source_before"]
            == report["restored"]
        ), "Restored data differs from the source snapshot"

        assert (
            report["source_before"]
            == report["source_after"]
        ), "Source changed during the experiment"

        report["verified_recovery_seconds"] = (
            time.monotonic() - recovery_started
        )

        report["source_unchanged"] = True
        report["all_records_restored"] = True

        print("[PASS] Record count matches")
        print("[PASS] Complete prediction data checksum matches")
        print("[PASS] Original database unchanged")

    finally:
        if created:
            execute(
                "dropdb",
                "-U", ADMIN,
                temporary_db
            )
            report["temporary_database_removed"] = True

            print("[PASS] Temporary restore database removed")

    report["status"] = "PASS"


if __name__ == "__main__":
    os.umask(0o077)

    report = {
        "test_id": "DR-01",
        "started_at_utc": utc(),
        "status": "FAIL",
    }

    try:
        main(report)

    except Exception as exc:
        report["execution_error"] = type(exc).__name__
        raise

    finally:
        report["finished_at_utc"] = utc()

        EVIDENCE.write_text(
            json.dumps(report, indent=2) + "\n"
        )

        print("\n=== DATABASE RECOVERY SUMMARY ===")
        print(json.dumps(report, indent=2))
