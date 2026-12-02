#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=scripts/common.sh
source "$ROOT_DIR/scripts/common.sh"
require_state
app_stack="$(state_value app_stack)"
stack_status="$(aws cloudformation describe-stacks --stack-name "$app_stack" --query 'Stacks[0].StackStatus' --output text)"
[[ "$stack_status" == "CREATE_COMPLETE" || "$stack_status" == "UPDATE_COMPLETE" || "$stack_status" == "UPDATE_ROLLBACK_COMPLETE" ]] || die "stack no estable: $stack_status"
endpoint="$(stack_output "$app_stack" ApiEndpoint)"
submission_id="$(python3 "$ROOT_DIR/scripts/verify_cloud.py" "$endpoint")"
table_name="$(stack_output "$app_stack" TableName)"
count="$(aws dynamodb scan --table-name "$table_name" --select COUNT --query Count --output text)"
echo "API: $endpoint"
echo "Submission verificada: $submission_id"
echo "Comprobantes actuales: $count"
echo "Verificacion integral completada."
