from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path

import pytest

from scripts import (
    build_artifacts,
    empty_versioned_bucket,
    inject_poison,
    package_source,
    state_update,
)
from scripts.build_artifacts import build_configuration
from scripts.package_source import package, source_files
from scripts.state_update import update
from scripts.validate_release import load_release, main, validate_release


def baseline():
    return {
        "ReleaseId": "v1",
        "FaultMode": "off",
        "EnableCanary": "false",
        "DeploymentStrategy": "AllAtOnce",
    }


def test_validate_release_contract_and_combinations(tmp_path, capsys):
    assert validate_release(baseline())["ReleaseId"] == "v1"
    canary = {**baseline(), "EnableCanary": "true", "DeploymentStrategy": "Canary10Percent5Minutes"}
    assert validate_release(canary)["EnableCanary"] == "true"
    for invalid in (
        {**baseline(), "extra": "x"},
        {**baseline(), "FaultMode": "bad"},
        {**baseline(), "EnableCanary": "maybe"},
        {**baseline(), "DeploymentStrategy": "Linear"},
        {**baseline(), "FaultMode": "canary"},
        {**baseline(), "EnableCanary": "true"},
    ):
        with pytest.raises(ValueError):
            validate_release(invalid)
    path = tmp_path / "release.json"
    path.write_text(json.dumps(baseline()), encoding="utf-8")
    assert load_release(path) == baseline()
    assert main([str(path)]) == 0
    assert '"ReleaseId": "v1"' in capsys.readouterr().out
    assert main([]) == 2


def test_load_release_reports_invalid_file(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("{", encoding="utf-8")
    with pytest.raises(ValueError, match="no se pudo leer"):
        load_release(path)


def test_build_configuration_validates_run_id():
    result = build_configuration("a" * 16, baseline())
    assert result["Parameters"]["RunId"] == "a" * 16
    with pytest.raises(ValueError):
        build_configuration("bad", baseline())


def test_package_replaces_release_without_mutating_source(tmp_path):
    root = tmp_path / "repo"
    (root / "release").mkdir(parents=True)
    (root / "app").mkdir()
    (root / "release" / "release.json").write_text(json.dumps(baseline()), encoding="utf-8")
    (root / "app" / "x.py").write_text("x=1\n", encoding="utf-8")
    candidate = tmp_path / "candidate.json"
    candidate_data = {**baseline(), "ReleaseId": "v2"}
    candidate.write_text(json.dumps(candidate_data), encoding="utf-8")
    output = tmp_path / "source.zip"
    package(root, candidate, output)
    with zipfile.ZipFile(output) as archive:
        bundled = json.loads(archive.read("release/release.json"))
        assert archive.read("app/x.py") == b"x=1\n"
    assert bundled["ReleaseId"] == "v2"
    assert json.loads((root / "release" / "release.json").read_text())["ReleaseId"] == "v1"
    assert source_files(root)


def test_real_repository_bundle_includes_guides(tmp_path):
    root = Path(__file__).resolve().parents[1]
    output = tmp_path / "source.zip"
    package(root, root / "release/release.json", output)
    with zipfile.ZipFile(output) as archive:
        names = set(archive.namelist())
    assert {"README.md", "LAB_GUIDE.md", "evidence/evidence-template.md"} <= names


def test_state_update_is_atomic(tmp_path):
    path = tmp_path / "state.json"
    path.write_text('{"a":"b"}', encoding="utf-8")
    update(path, "execution", "123")
    assert json.loads(path.read_text()) == {"a": "b", "execution": "123"}


def test_cli_entrypoints(tmp_path, monkeypatch, capsys):
    release_path = tmp_path / "release.json"
    release_path.write_text(json.dumps(baseline()), encoding="utf-8")
    output = tmp_path / "configuration.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "build_artifacts.py",
            "--run-id",
            "a" * 16,
            "--release",
            str(release_path),
            "--output",
            str(output),
        ],
    )
    assert build_artifacts.main() == 0
    assert json.loads(output.read_text())["Parameters"]["ReleaseId"] == "v1"

    root = tmp_path / "repo"
    (root / "release").mkdir(parents=True)
    (root / "app").mkdir()
    (root / "release" / "release.json").write_text(json.dumps(baseline()), encoding="utf-8")
    (root / "app" / "x.py").write_text("x=1\n", encoding="utf-8")
    bundle = tmp_path / "bundle.zip"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "package_source.py",
            "--root",
            str(root),
            "--release",
            str(release_path),
            "--output",
            str(bundle),
        ],
    )
    assert package_source.main() == 0 and bundle.exists()

    state = tmp_path / "state.json"
    state.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["state_update.py", str(state), "key", "value"])
    assert state_update.main() == 0
    assert json.loads(state.read_text())["key"] == "value"

    monkeypatch.setattr(empty_versioned_bucket, "empty_bucket", lambda _bucket: 3)
    monkeypatch.setattr(sys, "argv", ["empty_versioned_bucket.py", "bucket"])
    assert empty_versioned_bucket.main() == 0
    assert capsys.readouterr().out.strip() == "3"

    monkeypatch.setattr(inject_poison, "inject", lambda _queue: "message-1")
    monkeypatch.setattr(sys, "argv", ["inject_poison.py", "queue"])
    assert inject_poison.main() == 0
    assert capsys.readouterr().out.strip() == "message-1"
