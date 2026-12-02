#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

for command_name in aws python3 git zip; do
  command -v "$command_name" >/dev/null 2>&1 || { echo "Falta $command_name" >&2; exit 1; }
done
[[ "${AWS_REGION:-}" == "us-east-2" ]] || { echo "AWS_REGION debe ser us-east-2" >&2; exit 1; }
[[ "${AWS_DEFAULT_REGION:-}" == "us-east-2" ]] || { echo "AWS_DEFAULT_REGION debe ser us-east-2" >&2; exit 1; }
aws sts get-caller-identity --query '{Account:Account,Arn:Arn}' --output table
"$ROOT_DIR/scripts/bootstrap-python.sh"
.venv/bin/python -m pytest
.venv/bin/python -m ruff check app scripts tests
python3 scripts/validate_release.py release/release.json
aws cloudformation validate-template --template-body file://infra/tooling-stack.yaml >/dev/null
aws cloudformation validate-template --template-body file://infra/template.yaml >/dev/null
echo "Diagnostico completado."
