from __future__ import annotations

from app import api_handler, status_handler, worker_handler


class FakeBoto:
    def client(self, name):
        assert name == "sqs"
        return "sqs-client"

    def resource(self, name):
        assert name == "dynamodb"
        return self

    def Table(self, name):
        return f"table:{name}"


def test_lazy_clients_are_cached(monkeypatch):
    fake = FakeBoto()
    monkeypatch.setattr(api_handler, "boto3", fake)
    monkeypatch.setattr(api_handler, "_SQS", None)
    assert api_handler._sqs() == "sqs-client"
    assert api_handler._sqs() == "sqs-client"

    monkeypatch.setenv("TABLE_NAME", "submissions")
    monkeypatch.setattr(status_handler, "boto3", fake)
    monkeypatch.setattr(status_handler, "_DYNAMODB", None)
    assert status_handler._table() == "table:submissions"
    monkeypatch.setattr(worker_handler, "boto3", fake)
    monkeypatch.setattr(worker_handler, "_DYNAMODB", None)
    assert worker_handler._table() == "table:submissions"
