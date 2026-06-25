# AI-Powered Financial Transaction Processing Pipeline

[![CI](https://github.com/alemeno/transaction-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/alemeno/transaction-pipeline/actions)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

An asynchronous financial transaction processing backend that ingests raw CSV files, performs data cleaning, runs anomaly detection rules, classifies transactions using the Google Gemini LLM API, and generates detailed narrative summary reports.

Built with **FastAPI**, **Celery**, **Redis**, and **PostgreSQL**.

---

## System Architecture

```mermaid
flowchart TD
    subgraph Client Layer
        C[Client / curl / Frontend]
    end

    subgraph API Layer
        API[FastAPI Application]
    end

    subgraph Queue & Cache
        Redis[(Redis Broker)]
    end

    subgraph Worker Layer
        Worker[Celery Worker Processes]
    end

    subgraph Database
        DB[(PostgreSQL)]
    end

    subgraph External Services
        Gemini[Google Gemini 1.5 Flash]
    end

    C -- 1. Upload CSV / Query --> API
    API -- 2. Save Pending Job --> DB
    API -- 3. Enqueue Job Task --> Redis
    API -- 4. Return Accept Response (202) --> C
    Redis -- 5. Fetch Job Task --> Worker
    Worker -- 6. Run Pipeline --> Worker

    subgraph Processing Pipeline
        Clean[1. Data Cleaner]
        Anomaly[2. Anomaly Detection]
        Classify[3. LLM Batch Classification]
        Narrative[4. LLM Summary Generator]

        Clean --> Anomaly --> Classify --> Narrative
    end

    Worker -- Invoke Pipeline --> Processing Pipeline
    Classify -- Categorize Uncategorized --> Gemini
    Narrative -- Generate Narrative Summary --> Gemini
    Worker -- 7. Save Cleaned Txns & Summary --> DB
    Worker -- 8. Update Job Status to Completed --> DB
```

---

## Features

- **Asynchronous Ingestion**: FastAPI accepts CSV uploads and enqueues tasks to Celery immediately to prevent HTTP timeouts.
- **Robust Data Cleaning**: Normalizes varying date formats (`DD-MM-YYYY`, `YYYY/MM/DD`, `YYYY-MM-DD`), cleans/strips symbols, and deduplicates transactions.
- **Rules-Based Anomaly Detection**:
  - Flag transactions exceeding **3x the median** spend of the account.
  - Flag **USD charges** on known domestic-only merchants (e.g., Swiggy, IRCTC, Ola).
- **Gemini LLM Integration**:
  - Batch classification of uncategorized transactions (batches of 20) with exponential backoff retries.
  - Narrative generation providing overall spend summaries and risk assessments.
- **Dockerized Environment**: Fully containerized setup including FastAPI backend, Celery worker, Redis queue, PostgreSQL database, and Flower monitoring dashboard.
- **Alembic Database Migrations**: Proper database schema version control.
- **Linter & Type Checking**: Integrated pre-commit hooks using Ruff and MyPy.

---

## Directory Structure

```
├── alembic/                # DB Migrations configuration & version files
├── app/
│   ├── api/                # API router & routes definitions
│   ├── core/               # App configuration, custom exceptions, & logger setup
│   ├── db/                 # DB connections & models (Job, Transaction, JobSummary)
│   ├── pipeline/           # Cleaning, anomaly detection & Gemini LLM connectors
│   ├── schemas/            # Pydantic schema validation models
│   ├── tasks/              # Celery application & worker task definition
│   └── main.py             # App startup & initialization
├── docs/                   # Detailed API Documentation
├── tests/                  # Pytest unit & integration test suites
├── Dockerfile              # Docker image definition
├── docker-compose.yml      # Multi-container service definition
├── Makefile                # Task runner for development commands
└── requirements.txt        # Production dependencies
```

---

## Configuration

The application is configured using environment variables. You can copy `.env.example` to `.env` and fill in the values:

| Variable         | Description               | Example                                          |
| ---------------- | ------------------------- | ------------------------------------------------ |
| `DATABASE_URL`   | PostgreSQL connection URL | `postgresql://username:password@db:5432/alemeno` |
| `REDIS_URL`      | Redis connection URL      | `redis://redis:6379/0`                           |
| `GEMINI_API_KEY` | Google Gemini API Key     | `AIzaSy...`                                      |

> Get a Gemini API key from [Google AI Studio](https://aistudio.google.com/app/apikey).

---

## Setup & Running

### Prerequisites

- [Docker](https://www.docker.com/) and [Docker Compose](https://docs.docker.com/compose/) installed on your machine.

### Getting Started

1. **Clone the repository** and navigate to the project directory:

   ```bash
   git clone <repository_url>
   cd Alemeno
   ```

2. **Configure your environment**:

   ```bash
   cp .env.example .env
   # Add your real GEMINI_API_KEY to the .env file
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

---

## API Endpoints Quick Reference

See [API Documentation](docs/API.md) for full request/response schemas.

- `POST /jobs/upload` - Upload raw CSV
- `GET /jobs/{job_id}/status` - Check ingestion status
- `GET /jobs/{job_id}/results` - Fetch processed transactions, anomalies, & LLM narrative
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
make lint          # Checks for linting errors using Ruff
make format-check  # Validates code style
make type-check    # Runs MyPy static type analysis
```

---

## License

This project is licensed under the MIT License - see the [LICENSE](file:///home/s7g4/Projects/Alemeno/LICENSE) file for details.
