from __future__ import annotations

import sys

import pytest

from scripts import verify_cloud
from scripts.http_client import HttpResult


def result(status, body):
    return HttpResult(status=status, body=body, elapsed_ms=1)


def test_verify_retries_status_and_succeeds(monkeypatch):
    responses = iter(
        [
            result(202, {"submission_id": "a" * 24}),
            result(202, {"submission_id": "a" * 24}),
            result(404, {}),
            result(200, {"status": "receipt_ready"}),
        ]
    )
    monkeypatch.setattr(verify_cloud, "json_request", lambda *_args, **_kwargs: next(responses))
    monkeypatch.setattr(verify_cloud.time, "sleep", lambda _seconds: None)
    assert verify_cloud.verify("https://example.test", attempts=2) == "a" * 24


def test_verify_rejects_post_and_mismatched_id(monkeypatch):
    responses = iter([result(500, {}), result(202, {})])
    monkeypatch.setattr(verify_cloud, "json_request", lambda *_args, **_kwargs: next(responses))
    with pytest.raises(RuntimeError, match="POST inesperado"):
        verify_cloud.verify("https://example.test")

    responses = iter(
        [result(202, {"submission_id": "a" * 24}), result(202, {"submission_id": "b" * 24})]
    )
    monkeypatch.setattr(verify_cloud, "json_request", lambda *_args, **_kwargs: next(responses))
    with pytest.raises(RuntimeError, match="mismo submission_id"):
        verify_cloud.verify("https://example.test")


def test_verify_times_out_and_main(monkeypatch, capsys):
    responses = [
        result(202, {"submission_id": "a" * 24}),
        result(202, {"submission_id": "a" * 24}),
        result(404, {}),
    ]
    monkeypatch.setattr(verify_cloud, "json_request", lambda *_args, **_kwargs: responses.pop(0))
    monkeypatch.setattr(verify_cloud.time, "sleep", lambda _seconds: None)
    with pytest.raises(RuntimeError, match="no estuvo listo"):
        verify_cloud.verify("https://example.test", attempts=1)

    monkeypatch.setattr(verify_cloud, "verify", lambda _endpoint: "a" * 24)
    monkeypatch.setattr(sys, "argv", ["verify_cloud.py", "https://example.test"])
    assert verify_cloud.main() == 0
    assert capsys.readouterr().out.strip() == "a" * 24
