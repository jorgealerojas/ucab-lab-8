from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_templates_include_safety_and_learning_contracts():
    app = (ROOT / "infra/template.yaml").read_text(encoding="utf-8")
    tooling = (ROOT / "infra/tooling-stack.yaml").read_text(encoding="utf-8")
    recovery = (ROOT / "infra/cleanup-recovery-stack.yaml").read_text(encoding="utf-8")
    language_extensions = "  - AWS::LanguageExtensions"
    sam_transform = "  - AWS::Serverless-2016-10-31"
    assert language_extensions in app
    assert sam_transform in app
    assert app.index(language_extensions) < app.index(sam_transform)
    assert "ReportBatchItemFailures" in app
    assert "Canary10Percent5Minutes" in app
    assert "AutoPublishAliasAllProperties: true" in app
    assert "AutoPublishCodeSha256" not in app
    assert "maxReceiveCount: 2" in app
    assert "BillingMode: PAY_PER_REQUEST" in app
    assert "Manual" in tooling
    assert "PollForSourceChanges: false" in tooling
    assert "CAPABILITY_NAMED_IAM" in tooling
    assert "role/ucab8-${RunId}-*" in tooling
    assert "/aws/codebuild/ucab8-${RunId}-build" in tooling
    role_section = tooling.split("  CloudFormationExecutionRole:", 1)[1].split(
        "  PipelineRole:", 1
    )[0]
    assert "DeletionPolicy: Retain" in role_section
    assert "UpdateReplacePolicy: Retain" in role_section
    assert "cloudformation:CreateChangeSet" in role_section
    assert "aws:transform/LanguageExtensions" in role_section
    assert "aws:transform/Serverless-2016-10-31" in role_section
    assert "RoleName: !Sub ucab8-${RunId}-cleanup-recovery" in recovery
    assert "Service: cloudformation.amazonaws.com" in recovery
    assert "role/ucab8-${RunId}-*" in recovery
    assert "AdministratorAccess" not in recovery


def test_cleanup_preserves_dependency_order_and_has_bounded_recovery():
    cleanup = (ROOT / "scripts/cleanup-lab.sh").read_text(encoding="utf-8")
    recovery = (ROOT / "scripts/recover-cleanup.sh").read_text(encoding="utf-8")

    app_delete = 'delete-stack --stack-name "$app_stack" --role-arn "$deploy_role_arn"'
    tooling_delete = 'delete-stack --stack-name "$tooling_stack"'
    retained_role_delete = 'delete-role --role-name "$deploy_role_name"'
    assert cleanup.index(app_delete) < cleanup.index(tooling_delete)
    assert cleanup.index(tooling_delete) < cleanup.index(retained_role_delete)
    assert "recover-cleanup.sh" in cleanup

    assert 'require_state' in recovery
    assert 'recovery_stack="ucab-lab-8-${student_slug}-${run_id}-cleanup-recovery"' in recovery
    assert '--role-arn "$recovery_role_arn"' in recovery
    assert 'exec bash "$ROOT_DIR/scripts/cleanup-lab.sh"' in recovery
    assert "list-stacks" not in recovery


def test_shell_scripts_use_strict_mode_and_no_prefix_deletion():
    for path in (ROOT / "scripts").glob("*.sh"):
        text = path.read_text(encoding="utf-8")
        assert "set -euo pipefail" in text, path.name
        assert "list-stacks" not in text
        assert "describe-stacks --stack-name" in text or "stack_output" in text or path.name in {
            "common.sh",
            "doctor.sh",
            "publish-release.sh",
            "approve-release.sh",
            "bootstrap-python.sh",
            "wait-pipeline.sh",
        }


def test_documentation_contains_timing_evidence_and_cleanup():
    required = [
        "README.md",
        "LAB_GUIDE.md",
        "TROUBLESHOOTING.md",
        "evidence/evidence-template.md",
    ]
    for relative in required:
        assert (ROOT / relative).is_file(), relative
    guide = (ROOT / "LAB_GUIDE.md").read_text(encoding="utf-8")
    assert "1 h 45 min" in guide
    assert "Misión autónoma 1" in guide
    assert "Misión autónoma 2" in guide
    assert "cleanup-lab.sh" in guide
    assert guide.count("## Preguntas del informe") == 1
    assert "formato libre" in guide
    assert "capturas" in guide


def test_release_examples_all_validate():
    from scripts.validate_release import load_release

    for path in (ROOT / "release").glob("*.json"):
        assert load_release(path)["ReleaseId"]
