.PHONY: install run test lint format type-check docker clean help demo test-cov book book-serve audit

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

install: ## Install all dependencies
	pip install -r requirements.txt -r requirements-dev.txt

run: ## Start all services with Docker Compose
	docker compose up --build

run-detached: ## Start all services in background
	docker compose up --build -d

demo: ## Start the stack (if needed) and run the end-to-end sample pipeline
	docker compose up --build -d
	@echo "Waiting for the API to become healthy..."
	@until curl -sf http://localhost:8000/health > /dev/null; do sleep 1; done
	./scripts/run_demo.sh

test: ## Run tests
	pytest tests/ -v --tb=short

test-cov: ## Run tests with coverage report
	pytest tests/ -v --tb=short --cov=app --cov-report=term-missing --cov-report=html

lint: ## Run linter
	ruff check app/ tests/

format: ## Format code
	ruff format app/ tests/

format-check: ## Check formatting without changes
	ruff format --check app/ tests/

type-check: ## Run type checker
	mypy app/

audit: ## Check dependencies for known vulnerabilities
	pip-audit -r requirements.txt -r requirements-dev.txt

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

book: ## Build the mdBook documentation site (requires `cargo install mdbook`)
	mdbook build book

book-serve: ## Serve the mdBook site locally with live reload
	mdbook serve book --open
