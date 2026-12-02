#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=scripts/common.sh
source "$ROOT_DIR/scripts/common.sh"
require_state
[[ $# -eq 1 ]] || die "uso: scripts/publish-release.sh release/archivo.json"
release_path="$1"
[[ -f "$release_path" ]] || die "no existe $release_path"
python3 "$ROOT_DIR/scripts/validate_release.py" "$release_path" >/dev/null

bundle_path="$(mktemp /tmp/ucab-lab-8-source-XXXXXX.zip)"
trap 'rm -f "$bundle_path"' EXIT
python3 "$ROOT_DIR/scripts/package_source.py" \
  --root "$ROOT_DIR" --release "$release_path" --output "$bundle_path"
source_bucket="$(state_value source_bucket)"
pipeline_name="$(state_value pipeline_name)"
aws s3api put-object --bucket "$source_bucket" --key source/source.zip --body "$bundle_path" >/dev/null
execution_id="$(aws codepipeline start-pipeline-execution --name "$pipeline_name" --query pipelineExecutionId --output text)"
python3 "$ROOT_DIR/scripts/state_update.py" "$STATE_FILE" last_execution_id "$execution_id"
echo "Pipeline: $pipeline_name"
echo "Execution ID: $execution_id"
echo "Espere Build y luego ejecute scripts/approve-release.sh"
