# One command per verb (code-structure rule 10): CI, the gate script of the process system and people run the same
# targets. `claude plugin validate .` and the evals stay out: they need the Claude CLI and money. There is no `dev`
# or `run`: nothing here runs as a process.
.PHONY: help install docs docs-check lint format typecheck test check

help: ## Show this help.
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "} {printf "  %-10s %s\n", $$1, $$2}'

install: ## Install the dev tooling from the lockfile.
	uv sync --frozen

docs: ## Generate the project notebook.
	python3 shared/docs_page.py .

docs-check: ## Fail when the notebook's sources are wrong or docs/ changed after docs/index.html was built.
	python3 shared/docs_page.py check .
	python3 shared/docs_page.py . --check

lint: ## Formatting, lint rules, the shared-file sync and generated documentation.
	uv run ruff format --check .
	uv run ruff check .
	python3 tools/sync_shared.py --check
	python3 tools/skills_reference.py --check
	@$(MAKE) --no-print-directory docs-check

format: ## Apply formatting and safe lint fixes.
	uv run ruff format .
	uv run ruff check --fix .

typecheck: ## mypy in strict mode.
	uv run mypy

test: ## The offline tests.
	uv run pytest -q

check: lint typecheck test ## Everything CI runs.
