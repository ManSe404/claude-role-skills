# One command per verb (code-structure rule 10): CI, the gate script of the process system and people run the same
# targets. `claude plugin validate .` and the evals stay out: they need the Claude CLI and money.
.PHONY: help install lint format typecheck test check

help: ## Show this help.
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "} {printf "  %-10s %s\n", $$1, $$2}'

install: ## Install the dev tooling from the lockfile.
	uv sync --frozen

lint: ## Formatting, lint rules and the shared-file sync.
	uv run ruff format --check .
	uv run ruff check .
	python3 tools/sync_shared.py --check

format: ## Apply formatting and safe lint fixes.
	uv run ruff format .
	uv run ruff check --fix .

typecheck: ## mypy in strict mode.
	uv run mypy

test: ## The offline tests.
	uv run pytest -q

check: lint typecheck test ## Everything CI runs.
