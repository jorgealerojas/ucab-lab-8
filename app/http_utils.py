"""Utilidades pequenas para handlers HTTP API v2."""

from __future__ import annotations

import base64
import json
from typing import Any


def json_response(status_code: int, payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {"content-type": "application/json"},
        "body": json.dumps(payload, separators=(",", ":"), sort_keys=True),
    }


def request_json(event: dict[str, Any]) -> Any:
    body = event.get("body")
    if body is None:
        raise ValueError("falta el cuerpo JSON")
    if event.get("isBase64Encoded"):
        try:
            body = base64.b64decode(body, validate=True).decode()
        except (ValueError, UnicodeDecodeError) as exc:
            raise ValueError("cuerpo base64 invalido") from exc
    try:
        return json.loads(body)
    except (TypeError, json.JSONDecodeError) as exc:
        raise ValueError("cuerpo JSON invalido") from exc


def header(event: dict[str, Any], name: str) -> str | None:
    wanted = name.lower()
    for key, value in (event.get("headers") or {}).items():
        if key.lower() == wanted:
            return value
    return None
