from __future__ import annotations

import base64

import pytest

from app.http_utils import header, json_response, request_json


def test_json_response_and_case_insensitive_header():
    response = json_response(202, {"b": 2, "a": 1})
    assert response["statusCode"] == 202
    assert response["body"] == '{"a":1,"b":2}'
    assert header({"headers": {"IDEMPOTENCY-key": "abc"}}, "Idempotency-Key") == "abc"
    assert header({}, "missing") is None


def test_request_json_plain_and_base64():
    assert request_json({"body": '{"x":1}'}) == {"x": 1}
    encoded = base64.b64encode(b'{"x":2}').decode()
    assert request_json({"body": encoded, "isBase64Encoded": True}) == {"x": 2}


@pytest.mark.parametrize("event", [{}, {"body": "{"}, {"body": "!", "isBase64Encoded": True}])
def test_request_json_rejects_bad_bodies(event):
    with pytest.raises(ValueError):
        request_json(event)
