#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
STATE_DIR="$ROOT_DIR/.ucab-lab-8"
STATE_FILE="$STATE_DIR/state.json"

die() {
  echo "ERROR: $*" >&2
  exit 1
}

require_command() {
  command -v "$1" >/dev/null 2>&1 || die "falta el comando requerido: $1"
}

state_value() {
  local key="$1"
  python3 - "$STATE_FILE" "$key" <<'PY'
import json
import sys
with open(sys.argv[1], encoding="utf-8") as stream:
    data = json.load(stream)
value = data.get(sys.argv[2])
if value is None:
    raise SystemExit(f"estado no contiene {sys.argv[2]}")
print(value)
PY
}

require_state() {
  [[ -f "$STATE_FILE" ]] || die "no existe estado local; ejecute scripts/bootstrap-lab.sh"
  local expected_region expected_account actual_account
  expected_region="$(state_value region)"
  expected_account="$(state_value account_id)"
  [[ "${AWS_REGION:-}" == "$expected_region" ]] || die "AWS_REGION debe ser $expected_region"
  [[ "${AWS_DEFAULT_REGION:-}" == "$expected_region" ]] || die "AWS_DEFAULT_REGION debe ser $expected_region"
  actual_account="$(aws sts get-caller-identity --query Account --output text)"
  [[ "$actual_account" == "$expected_account" ]] || die "la cuenta activa no coincide con el estado"
}

stack_output() {
  local stack_name="$1" output_key="$2"
  aws cloudformation describe-stacks \
    --stack-name "$stack_name" \
    --query "Stacks[0].Outputs[?OutputKey=='$output_key'].OutputValue | [0]" \
    --output text
}
