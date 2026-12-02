#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=scripts/common.sh
source "$ROOT_DIR/scripts/common.sh"
require_state
tooling_stack="$(state_value tooling_stack)"
app_stack="$(state_value app_stack)"
source_bucket="$(state_value source_bucket)"
artifact_bucket="$(state_value artifact_bucket)"
pipeline_name="$(state_value pipeline_name)"
deploy_role_arn="$(state_value deploy_role_arn)"
deploy_role_name="${deploy_role_arn##*/}"

execution_id="$(state_value last_execution_id 2>/dev/null || true)"
if [[ -n "$execution_id" ]]; then
  aws codepipeline stop-pipeline-execution --pipeline-name "$pipeline_name" \
    --pipeline-execution-id "$execution_id" --abandon >/dev/null 2>&1 || true
fi
if aws cloudformation describe-stacks --stack-name "$app_stack" >/dev/null 2>&1; then
  if ! aws iam get-role --role-name "$deploy_role_name" >/dev/null 2>&1; then
    die "el rol $deploy_role_name no existe; ejecute ./scripts/recover-cleanup.sh"
  fi
  aws cloudformation delete-stack --stack-name "$app_stack" --role-arn "$deploy_role_arn"
  aws cloudformation wait stack-delete-complete --stack-name "$app_stack"
fi
python3 "$ROOT_DIR/scripts/empty_versioned_bucket.py" "$source_bucket" >/dev/null
python3 "$ROOT_DIR/scripts/empty_versioned_bucket.py" "$artifact_bucket" >/dev/null
aws cloudformation delete-stack --stack-name "$tooling_stack"
aws cloudformation wait stack-delete-complete --stack-name "$tooling_stack"
if aws iam get-role --role-name "$deploy_role_name" >/dev/null 2>&1; then
  if aws iam get-role-policy --role-name "$deploy_role_name" \
    --policy-name DeployApplication >/dev/null 2>&1; then
    aws iam delete-role-policy --role-name "$deploy_role_name" \
      --policy-name DeployApplication
  fi
  aws iam delete-role --role-name "$deploy_role_name"
fi
find "$STATE_DIR" -type f -delete
rmdir "$STATE_DIR"
echo "Cleanup completado para $tooling_stack y $app_stack."
