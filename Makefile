.PHONY: bootstrap test lint validate check

bootstrap:
	./scripts/bootstrap-python.sh

test:
	.venv/bin/python -m pytest

lint:
	.venv/bin/python -m ruff check app scripts tests
	shellcheck scripts/*.sh

validate:
	cfn-lint infra/tooling-stack.yaml infra/template.yaml infra/cleanup-recovery-stack.yaml

check: test lint validate
