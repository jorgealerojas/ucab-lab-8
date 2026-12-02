from __future__ import annotations

import json

from botocore.exceptions import ClientError

from app import worker_handler


def record(message_id="m1", valid=True):
    body = (
        json.dumps(
            {
                "schema_version": 1,
                "submission_id": "a" * 24,
                "student_id": "estudiante-07",
                "artifact_sha256": "b" * 64,
                "probe": False,
            }
        )
        if valid
        else "poison"
    )
    return {"messageId": message_id, "body": body}


class FakeTable:
    def __init__(self, error=None):
        self.error = error
        self.items = []

    def put_item(self, **kwargs):
        if self.error:
            raise self.error
        self.items.append(kwargs)


def client_error(code):
    return ClientError({"Error": {"Code": code, "Message": code}}, "PutItem")


def test_worker_creates_receipt_and_reports_only_poison(monkeypatch):
    table = FakeTable()
    monkeypatch.setattr(worker_handler, "_table", lambda: table)
    result = worker_handler.lambda_handler({"Records": [record(), record("bad", False)]}, None)
    assert result == {"batchItemFailures": [{"itemIdentifier": "bad"}]}
    assert table.items[0]["ConditionExpression"] == "attribute_not_exists(submission_id)"


def test_worker_treats_conditional_failure_as_duplicate(monkeypatch):
    monkeypatch.setattr(
        worker_handler, "_table", lambda: FakeTable(client_error("ConditionalCheckFailedException"))
    )
    assert worker_handler.lambda_handler({"Records": [record()]}, None) == {
        "batchItemFailures": []
    }


def test_worker_retries_operational_client_error(monkeypatch):
    table = FakeTable(client_error("ThrottlingException"))
    monkeypatch.setattr(worker_handler, "_table", lambda: table)
    assert worker_handler.lambda_handler({"Records": [record()]}, None) == {
        "batchItemFailures": [{"itemIdentifier": "m1"}]
    }
