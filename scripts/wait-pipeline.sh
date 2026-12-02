#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=scripts/common.sh
source "$ROOT_DIR/scripts/common.sh"
require_state
pipeline_name="$(state_value pipeline_name)"
execution_id="$(state_value last_execution_id)"

for _attempt in $(seq 1 120); do
  status="$(aws codepipeline get-pipeline-execution --pipeline-name "$pipeline_name" \
    --pipeline-execution-id "$execution_id" --query pipelineExecution.status --output text)"
  echo "Pipeline $execution_id: $status"
  case "$status" in
    Succeeded) exit 0 ;;
    Failed|Stopped|Superseded) exit 1 ;;
  esac
  sleep 5
done
die "timeout esperando el pipeline"
