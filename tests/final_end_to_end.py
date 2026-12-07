import json
import socket
import subprocess
import time
import uuid

from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]

KUBE = [
    "kubectl",
    "--context", "kind-aiops-local",
    "-n", "aiops",
]

def kubectl(*args):
    return subprocess.check_output(
        KUBE + list(args),
        text=True,
        timeout=60,
    ).strip()

def sql(query):
    return kubectl(
        "exec", "postgres-0", "--",
        "psql", "-U", "aiops_admin",
        "-d", "aiops",
        "-v", "ON_ERROR_STOP=1",
        "-Atc", query,
    )

def count():
    return int(sql("SELECT count(*) FROM predictions;"))

PORT = 18080
BASE = f"http://127.0.0.1:{PORT}"

def request(path, payload=None):
    data = None if payload is None else json.dumps(payload).encode()

    req = Request(
        BASE + path,
        data=data,
        headers={"Content-Type": "application/json"},
    )

    try:
        with urlopen(req, timeout=15) as r:
            return r.status, r.read().decode()
    except HTTPError as e:
        return e.code, e.read().decode()

metadata = json.loads(
    (ROOT / "artifacts/model_metadata.json").read_text()
)

service = json.loads(
    kubectl("get", "service", "aiops-api", "-o", "json")
)

ports = service["spec"]["ports"]

assert len(ports) == 1

remote_port = ports[0]["port"]

# Confirm the local test port is available.
with socket.socket() as sock:
    sock.bind(("127.0.0.1", PORT))

checks = []

def check(name, condition):
    assert condition, name
    checks.append({"check": name, "status": "PASS"})
    print(f"PASS: {name}")

log = ROOT / ".local/final-e2e-port-forward.log"
log.parent.mkdir(exist_ok=True)

with log.open("w") as output:
    proc = subprocess.Popen(
        KUBE + [
            "port-forward",
            "service/aiops-api",
            f"{PORT}:{remote_port}",
            "--address", "127.0.0.1",
        ],
        stdout=output,
        stderr=subprocess.STDOUT,
    )

    try:
        for _ in range(60):
            if proc.poll() is not None:
                raise RuntimeError("Port forwarding stopped")

            try:
                if request("/health/ready")[0] == 200:
                    break
            except OSError:
                pass

            time.sleep(1)
        else:
            raise RuntimeError("API readiness timed out")

        check("Liveness endpoint",
              request("/health/live")[0] == 200)

        check("Readiness endpoint",
              request("/health/ready")[0] == 200)

        status, body = request("/version")

        check("Deployed model version",
              status == 200 and
              json.loads(body)["model_version"]
              == metadata["model_version"])

        before = count()

        payload = {
            "product_type": "M",
            "air_temperature_k": 300.0,
            "process_temperature_k": 310.0,
            "rotational_speed_rpm": 1500,
            "torque_nm": 40.0,
            "tool_wear_min": 100,
        }

        status, body = request("/predict", payload)

        check("Successful prediction", status == 200)

        prediction = json.loads(body)

        check("Prediction class",
              prediction["predicted_failure"] == 0)

        check("Prediction score",
              0 <= prediction["failure_score"] <= 1)

        request_id = str(uuid.UUID(
            str(prediction["request_id"])
        ))

        persisted = int(sql(
            "SELECT count(*) FROM predictions "
            f"WHERE request_id = '{request_id}';"
        ))

        check("Prediction persisted exactly once",
              persisted == 1)

        after_valid = count()

        check("Database increased by one record",
              after_valid == before + 1)

        check("Invalid input rejected",
              request("/predict", {})[0] == 422)

        after_invalid = count()

        check("Invalid input not persisted",
              after_invalid == after_valid)

        status, metrics = request("/metrics")

        check("Prometheus metrics exposed",
              status == 200 and
              "aiops_http_requests_total" in metrics and
              "aiops_predictions_total" in metrics)

        result = {
            "test_id": "E2E-01",
            "status": "PASS",
            "timestamp_utc": datetime.now(
                timezone.utc
            ).isoformat(),
            "model_version": metadata["model_version"],
            "checks_passed": len(checks),
            "checks_failed": 0,
            "database_rows_before": before,
            "database_rows_after": after_invalid,
            "checks": checks,
        }

        path = ROOT / "docs/evidence/phase-h-final-e2e.json"

        path.write_text(json.dumps(result, indent=2) + "\n")

        print(json.dumps(result, indent=2))

    finally:
        proc.terminate()

        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
