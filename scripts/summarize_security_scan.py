import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCAN = ROOT / ".local/security-scan"

report = {
    "test_id": "SEC-03",
    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    "scanner": json.loads((SCAN / "version.json").read_text()),
    "status": "SCANNED_REVIEW_PENDING",
    "targets": {},
}

for name in ("inference", "postgres", "config"):
    data = json.loads(
        (SCAN / f"{name}.json").read_text()
    )

    results = data.get("Results") or []

    vulnerabilities = [
        v
        for target in results
        for v in target.get("Vulnerabilities") or []
    ]

    misconfigurations = [
        m
        for target in results
        for m in target.get("Misconfigurations") or []
        if m.get("Status", "FAIL") == "FAIL"
    ]

    counts = Counter(
        v.get("Severity", "UNKNOWN")
        for v in vulnerabilities
    )

    config_counts = Counter(
        m.get("Severity", "UNKNOWN")
        for m in misconfigurations
    )

    important = [
        {
            "id": v.get("VulnerabilityID"),
            "package": v.get("PkgName"),
            "severity": v.get("Severity"),
            "installed_version": v.get("InstalledVersion"),
            "fixed_version": v.get("FixedVersion"),
        }
        for v in vulnerabilities
        if v.get("Severity") in ("HIGH", "CRITICAL")
    ]

    config_findings = [
        {
            "target": target.get("Target"),
            "id": m.get("ID"),
            "severity": m.get("Severity"),
            "title": m.get("Title"),
        }
        for target in results
        for m in target.get("Misconfigurations") or []
        if m.get("Status", "FAIL") == "FAIL"
        and m.get("Severity") in ("HIGH", "CRITICAL")
    ]

    report["targets"][name] = {
        "scanned_result_groups": len(results),
        "vulnerability_counts": dict(counts),
        "misconfiguration_counts": dict(config_counts),
        "high_critical_with_known_fix": sum(
            bool(v["fixed_version"]) for v in important
        ),
        "high_critical_vulnerabilities": important,
        "high_critical_misconfigurations": config_findings,
    }

    print(f"\n=== {name.upper()} ===")
    print("Result groups:", len(results))
    print("Vulnerabilities:", dict(counts))
    print("Misconfigurations:", dict(config_counts))

    print("High/critical vulnerabilities with known fix:",
          report["targets"][name]["high_critical_with_known_fix"])

    for v in important[:25]:
        print(v)

    for m in config_findings[:25]:
        print(m)

path = ROOT / "docs/evidence/phase-f-security-scan.json"
path.write_text(json.dumps(report, indent=2) + "\n")

print("\nEvidence:", path.relative_to(ROOT))
print("Status:", report["status"])
