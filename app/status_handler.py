"""GET /submissions/{submission_id}: consulta el comprobante eventual."""

from __future__ import annotations

import os
import re
from typing import Any

import boto3

try:
    from .http_utils import json_response
except ImportError:
    from http_utils import json_response

_DYNAMODB = None


def _table():
    global _DYNAMODB
    if _DYNAMODB is None:
        _DYNAMODB = boto3.resource("dynamodb")
    return _DYNAMODB.Table(os.environ["TABLE_NAME"])


def lambda_handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    submission_id = (event.get("pathParameters") or {}).get("submission_id", "")
    if not re.fullmatch(r"[0-9a-f]{24}", submission_id):
        return json_response(400, {"error": "submission_id invalido"})
    result = _table().get_item(Key={"submission_id": submission_id}, ConsistentRead=True)
    item = result.get("Item")
    if item is None:
        return json_response(404, {"status": "pending_or_unknown", "submission_id": submission_id})
    return json_response(200, item)
