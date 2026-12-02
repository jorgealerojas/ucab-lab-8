#!/usr/bin/env python3
"""Carga acotada que mide exito y latencia sin buscar capacidad maxima."""

from __future__ import annotations

import argparse
import hashlib
import statistics
from concurrent.futures import ThreadPoolExecutor, as_completed

try:
    from .http_client import HttpResult, json_request
except ImportError:
    from http_client import HttpResult, json_request


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * fraction)))
    return ordered[index]


def run_one(endpoint: str, student: str, number: int) -> HttpResult:
    artifact = hashlib.sha256(f"artifact-{number}".encode()).hexdigest()
    return json_request(
        "POST",
        f"{endpoint.rstrip('/')}/submissions",
        {"student_id": student, "artifact_sha256": artifact},
        {"Idempotency-Key": f"load-{student}-{number:04d}"},
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("endpoint")
    parser.add_argument("--student", default="estudiante-load")
    parser.add_argument("--requests", type=int, default=100)
    parser.add_argument("--concurrency", type=int, default=10)
    args = parser.parse_args()
    if not 1 <= args.requests <= 150 or not 1 <= args.concurrency <= 20:
        parser.error("requests debe ser 1-150 y concurrency 1-20")
    with ThreadPoolExecutor(max_workers=args.concurrency) as executor:
        futures = [
            executor.submit(run_one, args.endpoint, args.student, i)
            for i in range(args.requests)
        ]
        results = [future.result() for future in as_completed(futures)]
    latencies = [result.elapsed_ms for result in results]
    accepted = sum(result.status == 202 for result in results)
    print(f"requests={len(results)} accepted={accepted} errors={len(results) - accepted}")
    print(
        f"latency_ms mean={statistics.fmean(latencies):.1f} "
        f"p50={percentile(latencies, 0.50):.1f} p95={percentile(latencies, 0.95):.1f}"
    )
    return 0 if accepted == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
