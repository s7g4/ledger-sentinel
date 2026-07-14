# Ledger Sentinel

[![CI](https://github.com/s7g4/ledger-sentinel/actions/workflows/ci.yml/badge.svg)](https://github.com/s7g4/ledger-sentinel/actions/workflows/ci.yml)
[![Docs](https://github.com/s7g4/ledger-sentinel/actions/workflows/docs.yml/badge.svg)](https://s7g4.github.io/ledger-sentinel/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

An asynchronous financial transaction processing backend that ingests raw CSV files, performs data cleaning, runs anomaly detection rules, classifies transactions using the Google Gemini LLM API, and generates narrative summary reports.

Built with **FastAPI**, **Celery**, **Redis**, and **PostgreSQL**. Ships with a **zero-config demo mode**: the full pipeline runs end to end with no API key required.

**Full documentation:** [s7g4.github.io/ledger-sentinel](https://s7g4.github.io/ledger-sentinel/), or build it locally with `make book-serve` (source in [`book/`](book/src/SUMMARY.md)).

---

## System Architecture

```mermaid
flowchart TD
    subgraph clientLayer ["Client Layer"]
        C[Client / curl / Frontend]
    end

    subgraph apiLayer ["API Layer"]
        API[FastAPI Application]
    end

    subgraph queueCache ["Queue & Cache"]
        Redis[(Redis Broker)]
    end

    subgraph workerLayer ["Worker Layer"]
        Worker[Celery Worker Processes]
    end

    subgraph database ["Database"]
        DB[(PostgreSQL)]
    end

    subgraph externalServices ["External Services"]
        Gemini[Google Gemini 1.5 Flash / Demo-Mode Fallback]
    end

    C -- 1. Upload CSV / Query --> API
    API -- 2. Save Pending Job --> DB
    API -- 3. Enqueue Job Task --> Redis
    API -- 4. Return Accept Response (202) --> C
    Redis -- 5. Fetch Job Task --> Worker
    Worker -- 6. Run Pipeline --> Worker

    subgraph pipeline ["Processing Pipeline"]
        Clean[1. Data Cleaner]
        Anomaly[2. Anomaly Detection]
        Classify[3. Batch Classification]
        Narrative[4. Narrative Generator]

        Clean --> Anomaly --> Classify --> Narrative
    end

    Worker -- Invoke Pipeline --> pipeline
    Classify -- Categorize Uncategorized --> Gemini
    Narrative -- Generate Narrative Summary --> Gemini
    Worker -- 7. Save Cleaned Txns & Summary --> DB
    Worker -- 8. Update Job Status to Completed --> DB
```

See [`book/src/architecture.md`](book/src/architecture.md) for a deeper walkthrough of each stage.

---

## Features

- **Asynchronous Ingestion**: FastAPI accepts CSV uploads and enqueues tasks to Celery immediately to prevent HTTP timeouts.
- **Zero-config demo mode**: no `GEMINI_API_KEY`? The pipeline automatically falls back to a deterministic, rule-based classifier and narrative generator, with no external API calls and no account needed. See [Demo Mode](book/src/demo_mode.md).
- **Robust Data Cleaning**: Normalizes varying date formats (`DD-MM-YYYY`, `YYYY/MM/DD`, `YYYY-MM-DD`), cleans/strips symbols, and deduplicates transactions.
- **Rules-Based Anomaly Detection**:
  - Flag transactions exceeding **3x the median** spend of the account.
  - Flag **USD charges** on known domestic-only merchants (e.g., Swiggy, IRCTC, Ola).
- **Gemini LLM Integration**:
  - Batch classification of uncategorized transactions (batches of 20) with exponential backoff retries.
  - Narrative generation providing overall spend summaries and risk assessments.
- **Dockerized Environment**: Fully containerized setup including FastAPI backend, Celery worker, Redis queue, PostgreSQL database, and Flower monitoring dashboard.
- **Alembic Database Migrations**: Proper database schema version control.
- **Optional API-key auth**: unset by default to keep the zero-config demo experience; set `API_KEY` to require it on every job-related route. See [Configuration](book/src/configuration.md).
- **99% test coverage**: pipeline, worker, API, and error-handling paths are all covered. See [Testing](book/src/testing.md).
- **Linter, Type Checking & Dependency Auditing**: Ruff, MyPy, and `pip-audit` all run in CI and via pre-commit hooks.

---

## Directory Structure

```
├── alembic/            # DB migrations configuration & version files
├── app/
│   ├── api/            # API router & route definitions
│   ├── core/           # App configuration & logger setup
│   ├── db/             # DB connections & models (Job, Transaction, JobSummary)
│   ├── pipeline/       # Cleaning, anomaly detection & classification/narrative connectors
│   ├── schemas/        # Pydantic schema validation models
│   ├── tasks/          # Celery application & worker task definition
│   └── main.py         # App startup & initialization
├── book/               # mdBook documentation site (architecture, demo mode, API reference, ...)
├── sample_data/        # Sample CSV used by the demo script and docs
├── scripts/            # run_demo.sh, the end-to-end demo runner
├── tests/              # Pytest unit & integration test suites
├── Dockerfile          # Docker image definition
├── docker-compose.yml  # Multi-container service definition
├── Makefile            # Task runner for development commands
└── requirements.txt    # Production dependencies
```

---

## Configuration

The application is configured using environment variables. Copy `.env.example` to `.env` and fill in the values:

| Variable         | Required | Description               | Example                                          |
| ---------------- | -------- | ------------------------- | ------------------------------------------------ |
| `DATABASE_URL`   | Yes      | PostgreSQL connection URL | `postgresql://postgres:postgres@db:5432/ledger_sentinel` |
| `REDIS_URL`      | Yes      | Redis connection URL      | `redis://redis:6379/0`                           |
| `GEMINI_API_KEY` | No       | Google Gemini API key. Omit to run in [demo mode](book/src/demo_mode.md). | `AIzaSy...` |
| `API_KEY`        | No       | Requires this value as the `X-API-Key` header on job-related routes. Unset keeps the API open. | `a-long-random-secret` |

> Get a Gemini API key from [Google AI Studio](https://aistudio.google.com/app/apikey), or leave it blank to try the full pipeline with zero setup. See [Configuration](book/src/configuration.md) for the full list of settings, including auth.

---

## Setup & Running

### Prerequisites

- [Docker](https://www.docker.com/) and [Docker Compose](https://docs.docker.com/compose/) installed on your machine.

### Getting Started

1. **Clone the repository** and navigate to the project directory:

   ```bash
   git clone https://github.com/s7g4/ledger-sentinel.git
   cd ledger-sentinel
   ```

2. **Configure your environment**:

   ```bash
   cp .env.example .env
   # Optionally add a real GEMINI_API_KEY, or leave it blank for demo mode
   ```

3. **Start all services**:

   ```bash
   make run
   ```

   Or if you don't have `make` installed:

   ```bash
   docker compose up --build
   ```

4. **Service Endpoints**:
   - **FastAPI backend**: `http://localhost:8000`
   - **Flower Celery Dashboard**: `http://localhost:5555`
   - **Interactive API Documentation (Swagger UI)**: `http://localhost:8000/docs`

5. **Try the full pipeline in one command**:

   ```bash
   make demo
   ```

   This starts the stack (if not already running) and uploads the bundled [`sample_data/transactions_sample.csv`](sample_data/transactions_sample.csv), polling until the job completes and printing the full results. No API key required.

---

## API Endpoints Quick Reference

See the [API Reference](book/src/api_reference.md) for full request/response schemas.

- `POST /jobs/upload` - Upload raw CSV
- `GET /jobs/{job_id}/status` - Check ingestion status
- `GET /jobs/{job_id}/results` - Fetch processed transactions, anomalies, & narrative summary
- `GET /jobs` - List all processed jobs
- `GET /health` - Liveliness & readiness check

---

## Testing

Locally run formatting checks, type validation, and the test suite:

### Local Prerequisites

Create a local Python virtual environment and install dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
```

### Run Tests

```bash
make test          # Runs Pytest
make test-cov      # Runs Pytest with a coverage report
make lint          # Checks for linting errors using Ruff
make format-check  # Validates code style
make type-check    # Runs MyPy static type analysis
make audit         # Checks dependencies for known vulnerabilities
```

See [Testing](book/src/testing.md) for what each test file covers and why.

---

## Roadmap

- One-click deploy templates for Render/Fly.io/Railway.
- Integration tests that run against real Postgres/Redis containers in CI, in addition to the current SQLite-backed unit tests.
- Pluggable classifier interface, so a non-Gemini model can be swapped in without touching `app/tasks/worker.py`.

---

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
