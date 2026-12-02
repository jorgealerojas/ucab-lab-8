from __future__ import annotations

import json

import pytest

from app import api_handler


class FakeSqs:
    def __init__(self):
        self.calls = []

    def send_message(self, **kwargs):
        self.calls.append(kwargs)
        return {"MessageId": "m1"}


def event(payload=None, key="request-0001"):
    return {
        "body": json.dumps(
            payload or {"student_id": "estudiante-07", "artifact_sha256": "a" * 64}
        ),
        "headers": {"idempotency-key": key},
        "requestContext": {"requestId": "req-1"},
    }


def test_api_accepts_and_sends_fifo_message(monkeypatch):
    sqs = FakeSqs()
    monkeypatch.setattr(api_handler, "_SQS", sqs)
    monkeypatch.setenv("QUEUE_URL", "queue-url")
    monkeypatch.setenv("RELEASE_ID", "v1")
    monkeypatch.setenv("FAULT_MODE", "off")
    response = api_handler.lambda_handler(event(), None)
    body = json.loads(response["body"])
    assert response["statusCode"] == 202
    assert body["release_id"] == "v1"
    assert sqs.calls[0]["MessageGroupId"] == "estudiante-07"
    assert sqs.calls[0]["MessageDeduplicationId"] == body["submission_id"]


def test_api_returns_400_without_sending(monkeypatch):
    sqs = FakeSqs()
    monkeypatch.setattr(api_handler, "_SQS", sqs)
    response = api_handler.lambda_handler(event(key="bad"), None)
    assert response["statusCode"] == 400
    assert sqs.calls == []


def test_api_controlled_fault_only_for_probe(monkeypatch):
    monkeypatch.setattr(api_handler, "_SQS", FakeSqs())
    monkeypatch.setenv("QUEUE_URL", "queue-url")
    monkeypatch.setenv("RELEASE_ID", "v2-fault")
    monkeypatch.setenv("FAULT_MODE", "canary")
    payload = {"student_id": "canary-probe", "artifact_sha256": "b" * 64, "probe": True}
    with pytest.raises(RuntimeError, match="fallo controlado"):
        api_handler.lambda_handler(event(payload), None)
