#!/usr/bin/env python3
"""Actualiza una clave simple del estado local mediante reemplazo atomico."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path


def update(path: Path, key: str, value: str) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    data[key] = value
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    parser.add_argument("key")
    parser.add_argument("value")
    args = parser.parse_args()
    update(args.path, args.key, args.value)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
