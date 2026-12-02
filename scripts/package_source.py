#!/usr/bin/env python3
"""Crea un bundle reproducible y sustituye solo el manifiesto de release."""

from __future__ import annotations

import argparse
import zipfile
from pathlib import Path

try:
    from .validate_release import load_release
except ImportError:
    from validate_release import load_release

INCLUDE_ROOTS = {
    ".gitignore",
    "LAB_GUIDE.md",
    "Makefile",
    "README.md",
    "TROUBLESHOOTING.md",
    "pyproject.toml",
    "app",
    "evidence",
    "infra",
    "pipeline",
    "release",
    "scripts",
    "tests",
}
EXCLUDED_PARTS = {"__pycache__", ".pytest_cache", ".ruff_cache", ".aws-sam"}


def source_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for name in sorted(INCLUDE_ROOTS):
        path = root / name
        if path.is_file():
            files.append(path)
        elif path.is_dir():
            files.extend(
                child
                for child in sorted(path.rglob("*"))
                if child.is_file()
                and not EXCLUDED_PARTS.intersection(child.parts)
                and child.suffix not in {".pyc", ".zip"}
            )
    return files


def package(root: Path, release_path: Path, output: Path) -> None:
    load_release(release_path)
    release_bytes = release_path.read_bytes()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in source_files(root):
            relative = path.relative_to(root).as_posix()
            content = release_bytes if relative == "release/release.json" else path.read_bytes()
            info = zipfile.ZipInfo(relative, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, content)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--release", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    package(args.root.resolve(), args.release.resolve(), args.output.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
