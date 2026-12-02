#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=scripts/common.sh
source "$ROOT_DIR/scripts/common.sh"

require_command aws
require_command python3
require_state

run_id="$(state_value run_id)"
student_slug="$(state_value student_slug)"
app_stack="$(state_value app_stack)"
recovery_stack="ucab-lab-8-${student_slug}-${run_id}-cleanup-recovery"

if aws cloudformation describe-stacks --stack-name "$app_stack" >/dev/null 2>&1; then
  echo "Creando el rol temporal de recuperación para $app_stack..."
  aws cloudformation deploy \
    --template-file "$ROOT_DIR/infra/cleanup-recovery-stack.yaml" \
    --stack-name "$recovery_stack" \
    --parameter-overrides "RunId=$run_id" \
    --capabilities CAPABILITY_NAMED_IAM \
    --no-fail-on-empty-changeset

  recovery_role_arn="$(stack_output "$recovery_stack" CleanupRecoveryRoleArn)"
  echo "Reintentando la eliminación de $app_stack con el rol temporal..."
  aws cloudformation delete-stack \
    --stack-name "$app_stack" \
    --role-arn "$recovery_role_arn"
  if ! aws cloudformation wait stack-delete-complete --stack-name "$app_stack"; then
    echo "Eventos recientes de $app_stack:" >&2
    aws cloudformation describe-stack-events \
      --stack-name "$app_stack" \
      --max-items 10 \
      --query 'StackEvents[].{Estado:ResourceStatus,Recurso:LogicalResourceId,Razon:ResourceStatusReason}' \
      --output table >&2 || true
    die "la aplicación no pudo eliminarse; el rol temporal se conservó para reintentar"
  fi
fi

if aws cloudformation describe-stacks --stack-name "$recovery_stack" >/dev/null 2>&1; then
  echo "Eliminando el rol temporal de recuperación..."
  aws cloudformation delete-stack --stack-name "$recovery_stack"
  aws cloudformation wait stack-delete-complete --stack-name "$recovery_stack"
fi

exec bash "$ROOT_DIR/scripts/cleanup-lab.sh"
