#!/usr/bin/env python3
"""Valida el contrato pequeño que controla cada liberacion."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

EXPECTED_KEYS = {"ReleaseId", "FaultMode", "EnableCanary", "DeploymentStrategy"}


def validate_release(data: Any) -> dict[str, str]:
    if not isinstance(data, dict) or set(data) != EXPECTED_KEYS:
        raise ValueError(f"release debe contener exactamente: {sorted(EXPECTED_KEYS)}")
    if not all(isinstance(value, str) for value in data.values()):
        raise ValueError("todos los valores de release deben ser textos")
    if not re.fullmatch(r"[A-Za-z0-9._-]{2,32}", data["ReleaseId"]):
        raise ValueError("ReleaseId invalido")
    if data["FaultMode"] not in {"off", "canary"}:
        raise ValueError("FaultMode debe ser off o canary")
    if data["EnableCanary"] not in {"true", "false"}:
        raise ValueError("EnableCanary debe ser true o false")
    if data["DeploymentStrategy"] not in {"AllAtOnce", "Canary10Percent5Minutes"}:
        raise ValueError("DeploymentStrategy no permitida")
    if data["EnableCanary"] == "false":
        if data["DeploymentStrategy"] != "AllAtOnce" or data["FaultMode"] != "off":
            raise ValueError("el baseline debe usar AllAtOnce y FaultMode=off")
    elif data["DeploymentStrategy"] != "Canary10Percent5Minutes":
        raise ValueError("una liberacion canary debe usar Canary10Percent5Minutes")
    return data


def load_release(path: Path) -> dict[str, str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"no se pudo leer {path}: {exc}") from exc
    return validate_release(data)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("uso: validate_release.py RUTA", file=sys.stderr)
        return 2
    try:
        release = load_release(Path(args[0]))
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(release, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
