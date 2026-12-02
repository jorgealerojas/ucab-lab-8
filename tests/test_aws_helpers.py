from __future__ import annotations

import json
import urllib.error

from scripts.empty_versioned_bucket import empty_bucket
from scripts.http_client import json_request, trusted_ssl_context
from scripts.inject_poison import inject


class FakePaginator:
    def paginate(self, **kwargs):
        assert kwargs == {"Bucket": "bucket"}
        return [
            {
                "Versions": [{"Key": "a", "VersionId": "1"}],
                "DeleteMarkers": [{"Key": "b", "VersionId": "2"}],
            },
            {},
        ]


class FakeS3:
    def __init__(self):
        self.deleted = []

    def get_paginator(self, name):
        assert name == "list_object_versions"
        return FakePaginator()

    def delete_objects(self, **kwargs):
        self.deleted.append(kwargs)


class FakeSqs:
    def send_message(self, **kwargs):
        assert kwargs["QueueUrl"] == "queue"
        assert kwargs["MessageGroupId"] == "controlled-poison"
        return {"MessageId": "m1"}


class FakeResponse:
    status = 202

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return b'{"ok":true}'


def test_empty_bucket_and_poison_injection():
    client = FakeS3()
    assert empty_bucket("bucket", client) == 2
    assert len(client.deleted[0]["Delete"]["Objects"]) == 2
    assert inject("queue", FakeSqs()) == "m1"


def test_http_client_success_and_error(monkeypatch):
    monkeypatch.setattr("urllib.request.urlopen", lambda *_args, **_kwargs: FakeResponse())
    success = json_request("POST", "https://example.test", {"x": 1})
    assert success.status == 202 and success.body == {"ok": True}

    error = urllib.error.HTTPError(
        "https://example.test", 500, "error", {}, None
    )
    error.read = lambda: json.dumps({"error": "boom"}).encode()

    def raise_error(*_args, **_kwargs):
        raise error

    monkeypatch.setattr("urllib.request.urlopen", raise_error)
    failed = json_request("GET", "https://example.test")
    assert failed.status == 500 and failed.body["error"] == "boom"


def test_http_client_builds_trusted_context():
    assert trusted_ssl_context().verify_mode != 0
