.PHONY: install run test lint format type-check docker clean help

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

install: ## Install all dependencies
	pip install -r requirements.txt -r requirements-dev.txt

run: ## Start all services with Docker Compose
	docker compose up --build

run-detached: ## Start all services in background
	docker compose up --build -d

test: ## Run tests
	pytest tests/ -v --tb=short

lint: ## Run linter
	ruff check app/ tests/

format: ## Format code
	ruff format app/ tests/

format-check: ## Check formatting without changes
	ruff format --check app/ tests/

type-check: ## Run type checker
	mypy app/

docker: ## Build Docker image
	docker compose build

clean: ## Remove caches and build artifacts
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type d -name .pytest_cache -exec rm -rf {} +
	find . -type d -name .mypy_cache -exec rm -rf {} +
	find . -type d -name .ruff_cache -exec rm -rf {} +
	rm -rf htmlcov/ .coverage coverage.xml

logs: ## Tail Docker Compose logs
	docker compose logs -f

down: ## Stop all services
	docker compose down -v
