.DEFAULT_GOAL := help
.PHONY: help install lint format typecheck test check build verify verify-all new clean

PY ?= 3.12

help: ## Show available commands
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

install: ## Create/refresh the workspace env with every package + dev tools
	uv sync --all-packages

lint: ## Lint and check formatting
	uv run ruff check .
	uv run ruff format --check .

format: ## Auto-fix lint issues and format code
	uv run ruff check --fix .
	uv run ruff format .

typecheck: ## Strict mypy over src/, scripts/ and every tests/ folder
	uv run mypy
	@status=0; for d in tests packages/*/tests; do \
		echo "mypy $$d"; uv run mypy "$$d" || status=1; \
	done; exit $$status

test: ## Run all tests with coverage
	uv run pytest --cov --cov-report=term-missing

check: lint typecheck test ## Everything CI runs, except per-wheel checks

build: ## Build one package: make build PKG=pyutils-kit
	@test -n "$(PKG)" || (echo "usage: make build PKG=<name>" && exit 1)
	uv build --package $(PKG) --out-dir dist/$(PKG)

verify: ## Test the built wheel in a clean env: make verify PKG=<name> [PY=3.12]
	@test -n "$(PKG)" || (echo "usage: make verify PKG=<name>" && exit 1)
	scripts/verify_wheel.sh $(PKG) $(PY)

verify-all: ## Verify every package's wheel
	@for p in packages/*/; do scripts/verify_wheel.sh $$(basename $$p) $(PY) || exit 1; done

new: ## Scaffold a package: make new NAME=<name> DESC="One-line summary"
	@test -n "$(NAME)" -a -n "$(DESC)" || (echo 'usage: make new NAME=<name> DESC="..."' && exit 1)
	uv run python scripts/new_package.py $(NAME) --description "$(DESC)"
	uv sync --all-packages

clean: ## Remove build artifacts and caches
	rm -rf dist build .pytest_cache .mypy_cache .ruff_cache .coverage htmlcov
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
