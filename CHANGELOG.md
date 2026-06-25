# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [1.0.0] - 2024-07-15

### Added
- FastAPI backend with 4 REST endpoints (upload, status, results, list)
- Celery + Redis async job processing pipeline
- Data cleaning: date normalization, currency stripping, deduplication
- Anomaly detection: 3x median and domestic-merchant USD flagging
- LLM classification via Gemini 1.5 Flash with batch processing
- LLM narrative summary generation with retry logic
- PostgreSQL persistence with Job, Transaction, JobSummary models
- Docker Compose orchestration (API, Worker, Redis, PostgreSQL, Flower)
- Alembic database migrations
- Health check endpoint
- Pydantic-settings configuration with startup validation
- Structured logging via structlog
- Pytest test suite
- GitHub Actions CI pipeline
- Ruff linter + formatter, MyPy type checking
- Pre-commit hooks
