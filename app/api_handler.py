"""POST /submissions: valida y desacopla el trabajo mediante SQS FIFO."""

from __future__ import annotations

import json
import logging
import os
from typing import Any

import boto3

try:
    from .domain import ValidationError, parse_submission
    from .http_utils import header, json_response, request_json
except ImportError:  # Lambda empaqueta el contenido de app/ en la raiz.
    from domain import ValidationError, parse_submission
    from http_utils import header, json_response, request_json

LOGGER = logging.getLogger(__name__)
LOGGER.setLevel(logging.INFO)
_SQS = None


def _sqs():
    global _SQS
    if _SQS is None:
        _SQS = boto3.client("sqs")
    return _SQS


def lambda_handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    release_id = os.environ.get("RELEASE_ID", "unknown")
    request_id = (event.get("requestContext") or {}).get("requestId", "unknown")
    try:
        payload = request_json(event)
        submission = parse_submission(payload, header(event, "Idempotency-Key"))
    except (ValueError, ValidationError) as exc:
        LOGGER.info(json.dumps({"event": "validation_failed", "request_id": request_id}))
        return json_response(400, {"error": str(exc), "release_id": release_id})

    if os.environ.get("FAULT_MODE", "off") == "canary" and submission.probe:
        LOGGER.error(
            json.dumps(
                {
                    "event": "controlled_canary_fault",
                    "request_id": request_id,
                    "release_id": release_id,
                }
            )
        )
        raise RuntimeError("fallo controlado de la version canary")

    _sqs().send_message(
        QueueUrl=os.environ["QUEUE_URL"],
        MessageBody=json.dumps(submission.message(), separators=(",", ":"), sort_keys=True),
        MessageGroupId=submission.student_id,
        MessageDeduplicationId=submission.submission_id,
        MessageAttributes={
            "release_id": {"DataType": "String", "StringValue": release_id},
        },
    )
    LOGGER.info(
        json.dumps(
            {
                "event": "submission_accepted",
                "request_id": request_id,
                "submission_id": submission.submission_id,
                "release_id": release_id,
            }
        )
    )
    return json_response(
        202,
        {
            "status": "accepted",
            "submission_id": submission.submission_id,
            "release_id": release_id,
        },
    )
