#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=scripts/common.sh
source "$ROOT_DIR/scripts/common.sh"
require_state
queue_url="$(stack_output "$(state_value app_stack)" QueueUrl)"
python3 "$ROOT_DIR/scripts/inject_poison.py" "$queue_url"
