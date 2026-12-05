import json
import math
import statistics
import time

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen
from urllib.error import HTTPError


URL = "http://aiops-api:8000/predict"

WORKERS = 8
DURATION = 150
MIN_INTERVAL = 0.1

PAYLOAD = json.dumps({
    "product_type": "M",
    "air_temperature_k": 300.0,
    "process_temperature_k": 310.0,
    "rotational_speed_rpm": 1500,
    "torque_nm": 40.0,
    "tool_wear_min": 100,
}).encode()


def worker(deadline):
    statuses = Counter()
    latencies = []
    successful_latencies = []

    while time.monotonic() < deadline:
        started = time.perf_counter()

        request = Request(
            URL,
            data=PAYLOAD,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urlopen(request, timeout=10) as response:
                body = json.loads(response.read())

                if (
                    response.status == 200
                    and body.get("request_id")
                    and body.get("predicted_failure") in (0, 1)
                ):
                    status = "200"
                else:
                    status = "invalid_response"

        except HTTPError as exc:
            status = str(exc.code)

        except Exception as exc:
            status = "transport_or_response_" + type(exc).__name__

        elapsed = time.perf_counter() - started
        latency_ms = elapsed * 1000

        statuses[status] += 1
        latencies.append(latency_ms)

        if status == "200":
            successful_latencies.append(latency_ms)

        remaining = deadline - time.monotonic()

        if remaining > 0:
            time.sleep(min(
                remaining,
                max(0, MIN_INTERVAL - elapsed),
            ))

    return statuses, latencies, successful_latencies


def summarize(values):
    if not values:
        return None

    ordered = sorted(values)

    def percentile(p):
        index = max(
            0, math.ceil(len(ordered) * p) - 1
        )
        return ordered[index]

    return {
        "mean_ms": statistics.mean(ordered),
        "p50_ms": percentile(0.50),
        "p95_ms": percentile(0.95),
        "p99_ms": percentile(0.99),
        "max_ms": ordered[-1],
    }


def main():
    started = time.monotonic()
    deadline = started + DURATION

    statuses = Counter()
    latencies = []
    successful_latencies = []

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = [
            pool.submit(worker, deadline)
            for _ in range(WORKERS)
        ]

        for future in futures:
            counts, all_ms, success_ms = future.result()
            statuses.update(counts)
            latencies.extend(all_ms)
            successful_latencies.extend(success_ms)

    elapsed = time.monotonic() - started

    total = sum(statuses.values())
    successful = statuses["200"]

    print(json.dumps({
        "workers": WORKERS,
        "configured_duration_seconds": DURATION,
        "actual_duration_seconds": elapsed,
        "requests_total": total,
        "successful_requests": successful,
        "unsuccessful_requests": total - successful,
        "success_rate": successful / total if total else 0,
        "requests_per_second": total / elapsed,
        "successful_requests_per_second": successful / elapsed,
        "status_counts": dict(statuses),
        "all_request_latency": summarize(latencies),
        "successful_request_latency": summarize(
            successful_latencies
        ),
    }), flush=True)


if __name__ == "__main__":
    main()
