from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ACCOUNT_ID = "123456789012"
RUN_ID = "0123456789abcdef"
STUDENT = "estudiante07"
APP_STACK = f"ucab-lab-8-{STUDENT}-{RUN_ID}-app"
TOOLING_STACK = f"ucab-lab-8-{STUDENT}-{RUN_ID}-tooling"
RECOVERY_STACK = f"ucab-lab-8-{STUDENT}-{RUN_ID}-cleanup-recovery"
RECOVERY_ROLE_ARN = f"arn:aws:iam::{ACCOUNT_ID}:role/ucab8-{RUN_ID}-cleanup-recovery"

FAKE_AWS = r"""#!/usr/bin/env python3
import json
import os
import sys
from pathlib import Path

args = sys.argv[1:]
state = Path(os.environ["FAKE_AWS_STATE"])
state.mkdir(parents=True, exist_ok=True)
with (state / "calls.jsonl").open("a", encoding="utf-8") as stream:
    stream.write(json.dumps(args) + "\n")

def option(name):
    return args[args.index(name) + 1]

if args[:2] == ["sts", "get-caller-identity"]:
    print(os.environ["FAKE_ACCOUNT_ID"])
elif args[:2] == ["cloudformation", "deploy"]:
    (state / f"{option('--stack-name')}.exists").touch()
elif args[:2] == ["cloudformation", "describe-stacks"]:
    stack = option("--stack-name")
    if stack == os.environ["FAKE_APP_STACK"]:
        exists = not (state / f"{stack}.deleted").exists()
    elif stack == os.environ["FAKE_TOOLING_STACK"]:
        exists = not (state / f"{stack}.deleted").exists()
    else:
        exists = (state / f"{stack}.exists").exists() and not (
            state / f"{stack}.deleted"
        ).exists()
    if not exists:
        raise SystemExit(255)
    if "--query" in args and "Outputs" in option("--query"):
        print(os.environ["FAKE_RECOVERY_ROLE_ARN"])
elif args[:2] == ["cloudformation", "delete-stack"]:
    stack = option("--stack-name")
    (state / f"{stack}.deleting").touch()
elif args[:2] == ["cloudformation", "wait"]:
    stack = option("--stack-name")
    if stack == os.environ["FAKE_APP_STACK"] and os.environ.get("FAKE_FAIL_APP_WAIT"):
        raise SystemExit(255)
    (state / f"{stack}.deleted").touch()
elif args[:2] == ["cloudformation", "describe-stack-events"]:
    print("simulated delete failure", file=sys.stderr)
elif args[:2] == ["iam", "get-role"]:
    if not os.environ.get("FAKE_DEPLOY_ROLE_EXISTS") or (state / "deploy-role.deleted").exists():
        raise SystemExit(255)
elif args[:2] == ["iam", "get-role-policy"]:
    if not os.environ.get("FAKE_DEPLOY_ROLE_EXISTS"):
        raise SystemExit(255)
elif args[:2] == ["iam", "delete-role"]:
    (state / "deploy-role.deleted").touch()
"""


def prepare_repo(tmp_path: Path) -> tuple[Path, dict[str, str], Path]:
    repo = tmp_path / "repo"
    scripts = repo / "scripts"
    infra = repo / "infra"
    scripts.mkdir(parents=True)
    infra.mkdir()
    for name in ("common.sh", "cleanup-lab.sh", "recover-cleanup.sh"):
        shutil.copy2(ROOT / "scripts" / name, scripts / name)
    shutil.copy2(ROOT / "infra/cleanup-recovery-stack.yaml", infra)
    (scripts / "empty_versioned_bucket.py").write_text("", encoding="utf-8")

    state_dir = repo / ".ucab-lab-8"
    state_dir.mkdir()
    state = {
        "account_id": ACCOUNT_ID,
        "region": "us-east-2",
        "run_id": RUN_ID,
        "student_slug": STUDENT,
        "tooling_stack": TOOLING_STACK,
        "app_stack": APP_STACK,
        "source_bucket": "source-bucket",
        "artifact_bucket": "artifact-bucket",
        "pipeline_name": f"ucab8-{RUN_ID}-delivery",
        "deploy_role_arn": f"arn:aws:iam::{ACCOUNT_ID}:role/ucab8-{RUN_ID}-cloudformation",
    }
    (state_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")

    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    fake_aws = fake_bin / "aws"
    fake_aws.write_text(FAKE_AWS, encoding="utf-8")
    fake_aws.chmod(0o755)
    fake_state = tmp_path / "fake-aws-state"
    env = os.environ.copy()
    env.update(
        {
            "PATH": f"{fake_bin}:{env['PATH']}",
            "AWS_REGION": "us-east-2",
            "AWS_DEFAULT_REGION": "us-east-2",
            "FAKE_AWS_STATE": str(fake_state),
            "FAKE_ACCOUNT_ID": ACCOUNT_ID,
            "FAKE_APP_STACK": APP_STACK,
            "FAKE_TOOLING_STACK": TOOLING_STACK,
            "FAKE_RECOVERY_ROLE_ARN": RECOVERY_ROLE_ARN,
        }
    )
    return repo, env, fake_state


def read_calls(fake_state: Path) -> list[list[str]]:
    return [
        json.loads(line)
        for line in (fake_state / "calls.jsonl").read_text(encoding="utf-8").splitlines()
    ]


def test_recovery_deletes_app_before_temporary_role_and_tooling(tmp_path: Path):
    repo, env, fake_state = prepare_repo(tmp_path)

    result = subprocess.run(
        ["bash", "scripts/recover-cleanup.sh"],
        cwd=repo,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "Cleanup completado" in result.stdout
    assert not (repo / ".ucab-lab-8").exists()
    calls = read_calls(fake_state)
    app_delete = ["cloudformation", "delete-stack", "--stack-name", APP_STACK]
    app_call = next(call for call in calls if call[:4] == app_delete)
    assert app_call[-2:] == ["--role-arn", RECOVERY_ROLE_ARN]
    app_index = calls.index(app_call)
    recovery_index = next(
        index
        for index, call in enumerate(calls)
        if call[:4] == ["cloudformation", "delete-stack", "--stack-name", RECOVERY_STACK]
    )
    tooling_index = next(
        index
        for index, call in enumerate(calls)
        if call[:4] == ["cloudformation", "delete-stack", "--stack-name", TOOLING_STACK]
    )
    assert app_index < recovery_index < tooling_index


def test_recovery_failure_preserves_state_and_stops_before_tooling(tmp_path: Path):
    repo, env, fake_state = prepare_repo(tmp_path)
    env["FAKE_FAIL_APP_WAIT"] = "1"

    result = subprocess.run(
        ["bash", "scripts/recover-cleanup.sh"],
        cwd=repo,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode != 0
    assert "el rol temporal se conservó" in result.stderr
    assert (repo / ".ucab-lab-8/state.json").is_file()
    calls = read_calls(fake_state)
    deleted_stacks = [call[3] for call in calls if call[:2] == ["cloudformation", "delete-stack"]]
    assert deleted_stacks == [APP_STACK]


def test_normal_cleanup_uses_and_then_removes_retained_deploy_role(tmp_path: Path):
    repo, env, fake_state = prepare_repo(tmp_path)
    env["FAKE_DEPLOY_ROLE_EXISTS"] = "1"

    result = subprocess.run(
        ["bash", "scripts/cleanup-lab.sh"],
        cwd=repo,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    calls = read_calls(fake_state)
    app_delete = next(
        call
        for call in calls
        if call[:4] == ["cloudformation", "delete-stack", "--stack-name", APP_STACK]
    )
    assert app_delete[-2:] == [
        "--role-arn",
        f"arn:aws:iam::{ACCOUNT_ID}:role/ucab8-{RUN_ID}-cloudformation",
    ]
    tooling_index = next(
        index
        for index, call in enumerate(calls)
        if call[:4] == ["cloudformation", "delete-stack", "--stack-name", TOOLING_STACK]
    )
    role_index = next(
        index for index, call in enumerate(calls) if call[:2] == ["iam", "delete-role"]
    )
    assert tooling_index < role_index
    assert not (repo / ".ucab-lab-8").exists()
