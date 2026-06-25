# Transaction Processing Pipeline

Async API that ingests a raw CSV of financial transactions, cleans it, runs anomaly detection, classifies uncategorised rows via Gemini, and stores everything in Postgres. Built with FastAPI + Celery + Redis.

## Setup

```bash
cp .env.example .env
# fill in your GEMINI_API_KEY

docker compose up --build
```

API will be at `http://localhost:8000`. The first build takes ~2 min.

> Note: `docker compose` (v2) not `docker-compose` (v1).

## Environment

```
DATABASE_URL=postgresql://user:password@db:5432/alemeno
REDIS_URL=redis://redis:6379/0
GEMINI_API_KEY=...
```

Get a free Gemini key at https://aistudio.google.com/app/apikey

## Endpoints

**Upload a CSV**
```bash
curl -X POST http://localhost:8000/jobs/upload \
  -F "file=@transactions.csv"
# {"job_id": "abc-123", "status": "pending"}
```

**Poll status**
```bash
curl http://localhost:8000/jobs/abc-123/status
```

**Full results** (once status=completed)
```bash
curl http://localhost:8000/jobs/abc-123/results
```

Returns cleaned transactions, flagged anomalies, per-category spend, and the LLM narrative.

**List jobs**
```bash
curl "http://localhost:8000/jobs?status=completed"
```

Swagger docs: `http://localhost:8000/docs`

## What the worker does

1. Reads the CSV and normalises it — three date formats, $ prefixes on amounts, lowercase currency codes, exact duplicates
2. Flags anomalies: amount >3× the account's own median, or USD on a domestic-only merchant (Zomato, IRCTC, etc.)
3. Batches uncategorised rows to Gemini for classification (up to 3 retries per batch with backoff). Failures are marked `llm_failed=true` and processing continues
4. One final Gemini call for a structured JSON summary — spend totals, top merchants, narrative, risk level
