"""Reglas puras del dominio de entregas."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Any

STUDENT_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{1,30}[a-z0-9]$")
SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
IDEMPOTENCY_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")


class ValidationError(ValueError):
    """Entrada invalida que debe convertirse en una respuesta HTTP 400."""


@dataclass(frozen=True)
class Submission:
    student_id: str
    artifact_sha256: str
    idempotency_key: str
    submission_id: str
    probe: bool = False

    def message(self) -> dict[str, Any]:
        return {
            "schema_version": 1,
            "submission_id": self.submission_id,
            "student_id": self.student_id,
            "artifact_sha256": self.artifact_sha256,
            "probe": self.probe,
        }


def _required_string(payload: dict[str, Any], name: str) -> str:
    value = payload.get(name)
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{name} debe ser un texto no vacio")
    return value.strip()


def submission_id_for(student_id: str, idempotency_key: str) -> str:
    material = f"{student_id}\0{idempotency_key}".encode()
    return hashlib.sha256(material).hexdigest()[:24]


def parse_submission(payload: Any, idempotency_key: str | None) -> Submission:
    if not isinstance(payload, dict):
        raise ValidationError("el cuerpo debe ser un objeto JSON")
    student_id = _required_string(payload, "student_id").lower()
    artifact_sha256 = _required_string(payload, "artifact_sha256").lower()
    key = (idempotency_key or "").strip()
    if not STUDENT_PATTERN.fullmatch(student_id):
        raise ValidationError("student_id debe usar 3-32 caracteres: letras, numeros o guiones")
    if not SHA256_PATTERN.fullmatch(artifact_sha256):
        raise ValidationError("artifact_sha256 debe contener 64 caracteres hexadecimales")
    if not IDEMPOTENCY_PATTERN.fullmatch(key):
        raise ValidationError("Idempotency-Key debe contener 8-128 caracteres seguros")
    probe = payload.get("probe", False)
    if not isinstance(probe, bool):
        raise ValidationError("probe debe ser booleano")
    return Submission(
        student_id=student_id,
        artifact_sha256=artifact_sha256,
        idempotency_key=key,
        submission_id=submission_id_for(student_id, key),
        probe=probe,
    )


def parse_worker_message(body: str) -> dict[str, Any]:
    try:
        payload = json.loads(body)
    except (TypeError, json.JSONDecodeError) as exc:
        raise ValidationError("mensaje SQS no es JSON valido") from exc
    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        raise ValidationError("schema_version de mensaje no soportada")
    submission_id = _required_string(payload, "submission_id")
    student_id = _required_string(payload, "student_id")
    artifact_sha256 = _required_string(payload, "artifact_sha256")
    if not re.fullmatch(r"[0-9a-f]{24}", submission_id):
        raise ValidationError("submission_id invalido")
    if not STUDENT_PATTERN.fullmatch(student_id) or not SHA256_PATTERN.fullmatch(artifact_sha256):
        raise ValidationError("contenido del mensaje invalido")
    return payload
