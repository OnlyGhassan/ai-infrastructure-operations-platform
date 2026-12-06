import json
import time

from datetime import datetime, timezone
from urllib.request import Request, urlopen
from urllib.error import HTTPError


URL = "http://aiops-api:8000/predict"
DURATION = 100
INTERVAL = 0.5

PAYLOAD = json.dumps({
    "product_type": "M",
    "air_temperature_k": 300.0,
    "process_temperature_k": 310.0,
    "rotational_speed_rpm": 1500,
    "torque_nm": 40.0,
    "tool_wear_min": 100,
}).encode()


def main():
    deadline = time.monotonic() + DURATION
    sequence = 0

    while time.monotonic() < deadline:
        started = time.monotonic()
        sequence += 1

        row = {
            "sequence": sequence,
            "timestamp_utc": datetime.now(
                timezone.utc
            ).isoformat(),
            "status": "unknown",
        }

        try:
            request = Request(
                URL,
                data=PAYLOAD,
                headers={
                    "Content-Type": "application/json"
                },
                method="POST",
            )

            with urlopen(request, timeout=5) as response:
                body = json.loads(response.read())

                valid = (
                    response.status == 200
                    and body.get("request_id")
                    and body.get("predicted_failure") == 0
                    and body.get("model_version")
                    == "ai4i-v1-d82acad3512b"
                )

                row["status"] = (
                    "200" if valid else "invalid_response"
                )

                row["request_id"] = body.get("request_id")

        except HTTPError as exc:
            row["status"] = str(exc.code)

        except Exception as exc:
            row["status"] = type(exc).__name__

        elapsed = time.monotonic() - started

        row["latency_ms"] = round(elapsed * 1000, 3)

        print(json.dumps(row), flush=True)

        time.sleep(max(0, INTERVAL - elapsed))


if __name__ == "__main__":
    main()
