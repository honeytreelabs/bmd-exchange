.PHONY: help update_deps test lint format format-check type check clean

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-14s %s\n", $$1, $$2}'

update_deps: ## Update the lock file and sync the environment
	uv lock -U
	uv sync

test: ## Run the test suite
	uv run pytest

lint: ## Run the ruff linter
	uv run ruff check

format: ## Auto-format the code base
	uv run ruff format
	uv run ruff check --fix

format-check: ## Verify formatting without changing files
	uv run ruff format --check

type: ## Run the type checker
	uv run ty check

check: lint format-check type test ## Run all static checks and the test suite

clean: ## Remove caches and build artefacts
	rm -rf .pytest_cache .ruff_cache dist build *.egg-info
