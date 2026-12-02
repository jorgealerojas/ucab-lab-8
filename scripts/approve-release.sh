#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=scripts/common.sh
source "$ROOT_DIR/scripts/common.sh"
require_state
pipeline_name="$(state_value pipeline_name)"

token="None"
for _attempt in $(seq 1 60); do
  build_status="$(aws codepipeline get-pipeline-state --name "$pipeline_name" \
    --query "stageStates[?stageName=='Build'].latestExecution.status | [0]" --output text)"
  [[ "$build_status" != "Failed" ]] || die "Build fallo; revise CodeBuild antes de aprobar"
  token="$(aws codepipeline get-pipeline-state --name "$pipeline_name" \
    --query "stageStates[?stageName=='Approve'].actionStates[] | [?actionName=='ApproveProduction'].latestExecution.token | [0]" \
    --output text)"
  [[ "$token" != "None" && "$token" != "null" && -n "$token" ]] && break
  sleep 5
done
[[ "$token" != "None" && "$token" != "null" && -n "$token" ]] || die "la aprobacion no estuvo disponible; revise Build"
aws codepipeline put-approval-result \
  --pipeline-name "$pipeline_name" \
  --stage-name Approve \
  --action-name ApproveProduction \
  --token "$token" \
  --result 'status=Approved,summary=Revision tecnica completada' >/dev/null
echo "Liberacion aprobada."
