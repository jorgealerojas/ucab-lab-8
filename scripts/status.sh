#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=scripts/common.sh
source "$ROOT_DIR/scripts/common.sh"
require_state
pipeline_name="$(state_value pipeline_name)"
app_stack="$(state_value app_stack)"
aws codepipeline get-pipeline-state --name "$pipeline_name" \
  --query 'stageStates[].{Stage:stageName,Status:latestExecution.status}' --output table
aws cloudformation describe-stacks --stack-name "$app_stack" \
  --query 'Stacks[0].{Stack:StackName,Status:StackStatus}' --output table 2>/dev/null || true
if aws cloudformation describe-stacks --stack-name "$app_stack" >/dev/null 2>&1; then
  queue_url="$(stack_output "$app_stack" QueueUrl)"
  dlq_url="$(stack_output "$app_stack" DeadLetterQueueUrl)"
  aws sqs get-queue-attributes --queue-url "$queue_url" --attribute-names ApproximateNumberOfMessages ApproximateNumberOfMessagesNotVisible --output table
  aws sqs get-queue-attributes --queue-url "$dlq_url" --attribute-names ApproximateNumberOfMessages --output table
fi
