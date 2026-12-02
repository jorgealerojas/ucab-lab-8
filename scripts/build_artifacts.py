#!/usr/bin/env python3
"""Genera la configuracion que CodePipeline entrega a CloudFormation."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

try:
    from .validate_release import load_release
except ImportError:
    from validate_release import load_release


def build_configuration(run_id: str, release: dict[str, str]) -> dict[str, dict[str, str]]:
    if not re.fullmatch(r"[0-9a-f]{16}", run_id):
        raise ValueError("RunId debe tener 16 digitos hexadecimales")
    return {"Parameters": {"RunId": run_id, **release}}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--release", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    configuration = build_configuration(args.run_id, load_release(args.release))
    args.output.write_text(json.dumps(configuration, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
