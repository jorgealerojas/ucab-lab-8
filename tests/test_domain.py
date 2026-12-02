from __future__ import annotations

import json

import pytest

from app.domain import (
    ValidationError,
    parse_submission,
    parse_worker_message,
    submission_id_for,
)


def valid_payload():
    return {"student_id": "Estudiante-07", "artifact_sha256": "a" * 64}


def test_parse_submission_normalizes_and_is_deterministic():
    submission = parse_submission(valid_payload(), "request-0001")
    assert submission.student_id == "estudiante-07"
    assert submission.submission_id == submission_id_for("estudiante-07", "request-0001")
    assert submission.message()["schema_version"] == 1


@pytest.mark.parametrize(
    ("payload", "key"),
    [
        (None, "request-0001"),
        ({"artifact_sha256": "a" * 64}, "request-0001"),
        ({"student_id": "x", "artifact_sha256": "a" * 64}, "request-0001"),
        ({"student_id": "estudiante-07", "artifact_sha256": "xyz"}, "request-0001"),
        (valid_payload(), "short"),
        ({**valid_payload(), "probe": "yes"}, "request-0001"),
    ],
)
def test_parse_submission_rejects_invalid_input(payload, key):
    with pytest.raises(ValidationError):
        parse_submission(payload, key)


def test_parse_worker_message_accepts_contract():
    body = json.dumps(parse_submission(valid_payload(), "request-0001").message())
    assert parse_worker_message(body)["student_id"] == "estudiante-07"


@pytest.mark.parametrize(
    "body",
    ["not-json", "[]", '{"schema_version":2}', '{"schema_version":1,"submission_id":"x"}'],
)
def test_parse_worker_message_rejects_poison(body):
    with pytest.raises(ValidationError):
        parse_worker_message(body)
