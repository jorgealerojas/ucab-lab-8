#!/usr/bin/env python3
"""Smoke test de la API desplegada, incluida la idempotencia observable."""

from __future__ import annotations

import argparse
import hashlib
import time

try:
    from .http_client import json_request
except ImportError:
    from http_client import json_request


def verify(endpoint: str, student: str = "verify-student", attempts: int = 15) -> str:
    key = f"verify-{time.time_ns()}"
    payload = {
        "student_id": student,
        "artifact_sha256": hashlib.sha256(key.encode()).hexdigest(),
    }
    headers = {"Idempotency-Key": key}
    first = json_request("POST", f"{endpoint.rstrip('/')}/submissions", payload, headers)
    second = json_request("POST", f"{endpoint.rstrip('/')}/submissions", payload, headers)
    if first.status != 202 or second.status != 202:
        raise RuntimeError(f"POST inesperado: {first.status}, {second.status}")
    first_id = first.body.get("submission_id")
    if not first_id or second.body.get("submission_id") != first_id:
        raise RuntimeError("la clave idempotente no produjo el mismo submission_id")
    for _ in range(attempts):
        result = json_request("GET", f"{endpoint.rstrip('/')}/submissions/{first_id}")
        if result.status == 200 and result.body.get("status") == "receipt_ready":
            return first_id
        time.sleep(2)
    raise RuntimeError("el comprobante no estuvo listo dentro del tiempo esperado")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("endpoint")
    args = parser.parse_args()
    print(verify(args.endpoint))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
