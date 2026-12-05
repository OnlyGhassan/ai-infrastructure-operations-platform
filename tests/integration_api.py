import hashlib
import json
import math
import subprocess
import time

from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from uuid import UUID

import joblib
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
BASE_URL = "http://127.0.0.1:8000"

EVIDENCE = ROOT / "docs/evidence/phase-b-integration.json"

FEATURE_MAPPING = {
    "product_type": "Type",
    "air_temperature_k": "Air temperature [K]",
    "process_temperature_k": "Process temperature [K]",
    "rotational_speed_rpm": "Rotational speed [rpm]",
    "torque_nm": "Torque [Nm]",
    "tool_wear_min": "Tool wear [min]",
}

results = []


def http(path, payload=None):
    request = Request(
        BASE_URL + path,
        data=(
            json.dumps(payload).encode()
            if payload is not None else None
        ),
        headers={"Content-Type": "application/json"},
        method="POST" if payload is not None else "GET",
    )

    try:
        with urlopen(request, timeout=15) as response:
            return response.status, json.loads(
                response.read()
            )
    except HTTPError as error:
        return error.code, json.loads(error.read())


def sql(query):
    return subprocess.check_output(
        [
            "docker", "compose", "exec", "-T", "db",
            "psql", "-X", "-qAt",
            "-v", "ON_ERROR_STOP=1",
            "-U", "aiops_admin",
            "-d", "aiops",
            "-c", query,
        ],
        cwd=ROOT,
        text=True,
        timeout=30,
    ).strip()


def count_rows():
    return int(sql("SELECT count(*) FROM predictions;"))


def check(test_id, description, condition, observed):
    result = {
        "id": test_id,
        "description": description,
        "status": "PASS" if condition else "FAIL",
        "observed": observed,
        "timestamp_utc": datetime.now(
            timezone.utc
        ).isoformat(),
    }

    results.append(result)

    print(
        f"[{result['status']}] {test_id}: "
        f"{description} — {observed}",
        flush=True,
    )

    if not condition:
        raise AssertionError(description)


def verify_prediction(payload, model, metadata):
    frame = pd.DataFrame([{
        target: payload[source]
        for source, target in FEATURE_MAPPING.items()
    }])

    expected_score = float(
        model.predict_proba(frame)[0, 1]
    )

    threshold = metadata["classification_threshold"]

    expected_class = int(expected_score >= threshold)

    status, response = http("/predict", payload)

    assert status == 200, response

    assert response["model_version"] == (
        metadata["model_version"]
    )

    assert response["classification_threshold"] == threshold

    assert response["predicted_failure"] == expected_class

    assert math.isclose(
        response["failure_score"],
        expected_score,
        rel_tol=0,
        abs_tol=1e-10,
    )

    return response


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

    print("\n=== API INTEGRATION TESTS ===\n")

    live = http("/health/live")
    ready = http("/health/ready")

    check(
        "B-01",
        "Application health",
        live[0] == 200 and ready[0] == 200,
        {"live": live, "ready": ready},
    )

    status, version = http("/version")

    check(
        "B-02",
        "Expected model version",
        status == 200 and version["model_version"]
        == metadata["model_version"],
        version,
    )

    samples = pd.read_csv(
        ROOT / "analytics/exports/heldout_predictions.csv"
    )

    payloads = []
    responses = []

    before = count_rows()

    for predicted_class, test_id in [
        (0, "B-03"),
        (1, "B-04"),
    ]:
        row = samples[
            samples["predicted_failure"] == predicted_class
        ].iloc[0]

        payload = {
            "product_type": str(row["Type"]),
            "air_temperature_k": float(
                row["Air temperature [K]"]
            ),
            "process_temperature_k": float(
                row["Process temperature [K]"]
            ),
            "rotational_speed_rpm": int(
                row["Rotational speed [rpm]"]
            ),
            "torque_nm": float(row["Torque [Nm]"]),
            "tool_wear_min": int(row["Tool wear [min]"]),
        }

        response = verify_prediction(
            payload, model, metadata
        )

        payloads.append(payload)
        responses.append(response)

        check(
            test_id,
            "API prediction matches local model",
            response["predicted_failure"] == predicted_class,
            response,
        )

    for payload, response in zip(payloads, responses):
        request_id = str(UUID(response["request_id"]))

        row = json.loads(sql(f"""
            SELECT row_to_json(p)
            FROM predictions p
            WHERE request_id = '{request_id}';
        """))

        assert row["model_version"] == response["model_version"]
        assert row["input_features"] == payload
        assert row["predicted_failure"] == response[
            "predicted_failure"
        ]
        assert math.isclose(
            row["failure_score"],
            response["failure_score"],
            abs_tol=1e-10,
        )

    check(
        "B-05",
        "Database persistence and record consistency",
        count_rows() == before + 2,
        {"before": before, "after": count_rows()},
    )

    valid = payloads[0]
    invalid_cases = [
        (
            "B-06", "Invalid product type",
            {**valid, "product_type": "INVALID"},
        ),
        (
            "B-07", "Missing required field",
            {
                k: v for k, v in valid.items()
                if k != "torque_nm"
            },
        ),
        (
            "B-08", "Negative tool wear",
            {**valid, "tool_wear_min": -1},
        ),
        (
            "B-09", "Unexpected field",
            {**valid, "unknown_field": 123},
        ),
        (
            "B-10", "Incorrect data type",
            {**valid, "rotational_speed_rpm": "1500"},
        ),
    ]

    before_invalid = count_rows()

    for test_id, description, payload in invalid_cases:
        status, _ = http("/predict", payload)

        check(
            test_id,
            description,
            status == 422,
            {"http_status": status},
        )

    check(
        "B-11",
        "Invalid requests do not persist records",
        count_rows() == before_invalid,
        {
            "before": before_invalid,
            "after": count_rows(),
        },
    )

    privileges = sql("""
        SELECT
            NOT rolsuper
            AND NOT rolcreatedb
            AND NOT rolcreaterole
            AND has_table_privilege(
                rolname, 'predictions', 'SELECT'
            )
            AND has_table_privilege(
                rolname, 'predictions', 'INSERT'
            )
            AND NOT has_table_privilege(
                rolname, 'predictions', 'UPDATE'
            )
            AND NOT has_table_privilege(
                rolname, 'predictions', 'DELETE'
            )
            AND NOT has_table_privilege(
                rolname, 'predictions', 'TRUNCATE'
            )
        FROM pg_roles
        WHERE rolname = 'aiops_app';
    """)

    check(
        "B-12",
        "Restricted application database role",
        privileges == "t",
        privileges,
    )

    print("\n=== CONTROLLED DATABASE FAILURE ===\n")

    before_failure = count_rows()

    try:
        subprocess.run(
            ["docker", "compose", "stop", "db"],
            cwd=ROOT,
            check=True,
        )

        prediction_status, prediction_response = http(
            "/predict", valid
        )

        readiness_status, readiness_response = http(
            "/health/ready"
        )

        check(
            "B-13",
            "Controlled database failure",
            prediction_status == 503
            and readiness_status == 503,
            {
                "prediction_status": prediction_status,
                "prediction_response": prediction_response,
                "readiness_status": readiness_status,
                "readiness_response": readiness_response,
            },
        )

        live_status, live_response = http("/health/live")

        check(
            "B-14",
            "Liveness remains healthy during DB failure",
            live_status == 200,
            live_response,
        )

    finally:
        print("\nRestarting PostgreSQL...")

        recovery_started = time.monotonic()

        subprocess.run(
            ["docker", "compose", "start", "db"],
            cwd=ROOT,
            check=True,
        )

        deadline = time.monotonic() + 60

        while time.monotonic() < deadline:
            status, _ = http("/health/ready")

            if status == 200:
                break

            time.sleep(2)
        else:
            raise RuntimeError(
                "Readiness did not recover within 60 seconds"
            )

    recovery_seconds = (
        time.monotonic() - recovery_started
    )

    assert count_rows() == before_failure

    recovered = verify_prediction(valid, model, metadata)

    check(
        "B-15",
        "Service and persistence recovered",
        count_rows() == before_failure + 1,
        {
            "observed_recovery_seconds": recovery_seconds,
            "prediction": recovered,
            "rows_before_failure": before_failure,
            "rows_after_recovery": count_rows(),
        },
    )


if __name__ == "__main__":
    started_at = datetime.now(timezone.utc)

    error = None

    try:
        main()
    except Exception as exc:
        error = type(exc).__name__
        raise
    finally:
        EVIDENCE.parent.mkdir(
            parents=True, exist_ok=True
        )

        report = {
            "environment": "Local Docker Compose",
            "started_at_utc": started_at.isoformat(),
            "finished_at_utc": datetime.now(
                timezone.utc
            ).isoformat(),
            "passed": sum(
                r["status"] == "PASS" for r in results
            ),
            "failed": sum(
                r["status"] == "FAIL" for r in results
            ),
            "planned_checks": 15,
            "execution_error": error,
            "results": results,
        }

        EVIDENCE.write_text(
            json.dumps(report, indent=2) + "\n"
        )

        print("\n=== TEST SUMMARY ===")
        print(f"Passed: {report['passed']}/15")
        print(f"Failed checks: {report['failed']}")
        print(f"Execution error: {error}")
        print(f"Evidence: {EVIDENCE.relative_to(ROOT)}")
