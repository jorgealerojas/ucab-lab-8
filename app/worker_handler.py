"""Consumidor idempotente de SQS con respuesta parcial de lote."""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from typing import Any

import boto3
from botocore.exceptions import ClientError

try:
    from .domain import ValidationError, parse_worker_message
except ImportError:
    from domain import ValidationError, parse_worker_message

LOGGER = logging.getLogger(__name__)
LOGGER.setLevel(logging.INFO)
_DYNAMODB = None


def _table():
    global _DYNAMODB
    if _DYNAMODB is None:
        _DYNAMODB = boto3.resource("dynamodb")
    return _DYNAMODB.Table(os.environ["TABLE_NAME"])


def _process_record(record: dict[str, Any]) -> None:
    payload = parse_worker_message(record.get("body", ""))
    item = {
        "submission_id": payload["submission_id"],
        "student_id": payload["student_id"],
        "artifact_sha256": payload["artifact_sha256"],
        "status": "receipt_ready",
        "processed_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        _table().put_item(
            Item=item,
            ConditionExpression="attribute_not_exists(submission_id)",
        )
        LOGGER.info(json.dumps({"event": "receipt_created", **item}))
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code")
        if code == "ConditionalCheckFailedException":
            LOGGER.info(
                json.dumps(
                    {"event": "duplicate_ignored", "submission_id": payload["submission_id"]}
                )
            )
            return
        raise


def lambda_handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    failures = []
    for record in event.get("Records", []):
        message_id = record.get("messageId", "unknown")
        try:
            _process_record(record)
        except (ClientError, ValidationError, KeyError, TypeError) as exc:
            LOGGER.error(
                json.dumps(
                    {"event": "record_failed", "message_id": message_id, "error": str(exc)}
                )
            )
            failures.append({"itemIdentifier": message_id})
    return {"batchItemFailures": failures}
