from __future__ import annotations

import json

from app import status_handler


class FakeTable:
    def __init__(self, item):
        self.item = item
        self.calls = []

    def get_item(self, **kwargs):
        self.calls.append(kwargs)
        return {} if self.item is None else {"Item": self.item}


def test_status_validates_identifier():
    response = status_handler.lambda_handler({"pathParameters": {"submission_id": "bad"}}, None)
    assert response["statusCode"] == 400


def test_status_returns_pending_and_ready(monkeypatch):
    pending = FakeTable(None)
    monkeypatch.setattr(status_handler, "_table", lambda: pending)
    identifier = "a" * 24
    event = {"pathParameters": {"submission_id": identifier}}
    response = status_handler.lambda_handler(event, None)
    assert response["statusCode"] == 404
    ready = FakeTable({"submission_id": identifier, "status": "receipt_ready"})
    monkeypatch.setattr(status_handler, "_table", lambda: ready)
    response = status_handler.lambda_handler(event, None)
    assert response["statusCode"] == 200
    assert json.loads(response["body"])["status"] == "receipt_ready"
