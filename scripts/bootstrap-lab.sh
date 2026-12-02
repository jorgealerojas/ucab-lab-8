#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=scripts/common.sh
source "$ROOT_DIR/scripts/common.sh"

require_command aws
require_command python3
[[ $# -eq 1 ]] || die "uso: scripts/bootstrap-lab.sh estudiante07"
student_slug="$1"
[[ "$student_slug" =~ ^[a-z0-9][a-z0-9-]{1,10}[a-z0-9]$ ]] || die "identificador debe tener 3-12 caracteres seguros"
[[ "${AWS_REGION:-}" == "us-east-2" ]] || die "AWS_REGION debe ser us-east-2"
[[ "${AWS_DEFAULT_REGION:-}" == "us-east-2" ]] || die "AWS_DEFAULT_REGION debe ser us-east-2"
[[ ! -e "$STATE_FILE" ]] || die "ya existe $STATE_FILE; limpie el laboratorio anterior"

account_id="$(aws sts get-caller-identity --query Account --output text)"
run_id="$(python3 -c 'import secrets; print(secrets.token_hex(8))')"
tooling_stack="ucab-lab-8-${student_slug}-${run_id}-tooling"
app_stack="ucab-lab-8-${student_slug}-${run_id}-app"

aws cloudformation deploy \
  --template-file "$ROOT_DIR/infra/tooling-stack.yaml" \
  --stack-name "$tooling_stack" \
  --parameter-overrides "RunId=$run_id" "AppStackName=$app_stack" \
  --capabilities CAPABILITY_NAMED_IAM \
  --no-fail-on-empty-changeset

mkdir -p "$STATE_DIR"
source_bucket="$(stack_output "$tooling_stack" SourceBucketName)"
artifact_bucket="$(stack_output "$tooling_stack" ArtifactBucketName)"
pipeline_name="$(stack_output "$tooling_stack" PipelineName)"
deploy_role_arn="$(stack_output "$tooling_stack" CloudFormationExecutionRoleArn)"
python3 - "$STATE_FILE" <<PY
import json
from pathlib import Path
data = {
  "account_id": "$account_id",
  "region": "us-east-2",
  "run_id": "$run_id",
  "student_slug": "$student_slug",
  "tooling_stack": "$tooling_stack",
  "app_stack": "$app_stack",
  "source_bucket": "$source_bucket",
  "artifact_bucket": "$artifact_bucket",
  "pipeline_name": "$pipeline_name",
  "deploy_role_arn": "$deploy_role_arn"
}
Path("$STATE_FILE").write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
PY
echo "Run ID: $run_id"
echo "Tooling stack: $tooling_stack"
echo "App stack: $app_stack"
echo "Siguiente paso: scripts/publish-release.sh release/release.json"
