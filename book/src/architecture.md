# Architecture

## System overview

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

## Request flow

```mermaid
sequenceDiagram
    participant Client
    participant API as FastAPI
    participant Redis
    participant Worker as Celery Worker
    participant DB as PostgreSQL

    Client->>API: POST /jobs/upload
    API->>DB: save Job (pending)
    API->>Redis: enqueue task
    API-->>Client: 202 Accepted { job_id }
    Redis->>Worker: fetch task
    Worker->>Worker: run pipeline (clean, detect, classify, narrate)
    Worker->>DB: save results
    Worker->>DB: mark job completed
    Client->>API: GET /jobs/{id}/results
    API->>DB: read results
    API-->>Client: transactions, anomalies, summary
```

The upload endpoint never blocks on processing: it writes a `pending` `Job`
row, hands the file path to Celery, and returns `202 Accepted` immediately.
All the actual work happens in the worker process.

## Components

| Component | Responsibility |
|---|---|
| **FastAPI app** (`app/api/routes.py`) | Accepts uploads, exposes job status/results/list endpoints, and a `/health` check. |
| **Celery worker** (`app/tasks/worker.py`) | Runs the four-stage pipeline for a single job and persists the outcome. |
| **Redis** | Message broker and result backend for Celery. |
| **PostgreSQL** | Stores `Job`, `Transaction`, and `JobSummary` rows (see `app/db/models.py`). |
| **Gemini / demo classifier** (`app/pipeline/llm.py`) | Classifies uncategorized transactions and writes the narrative summary, backed by the real Gemini API or a deterministic fallback in [demo mode](./demo_mode.md). |

## The processing pipeline

Each job passes through four stages, in order, inside `process_csv_job`:

1. **Clean** (`app/pipeline/cleaner.py`): normalizes dates across three
   input formats, strips `$` and whitespace from amounts, coerces
   currency/status casing, fills in missing transaction IDs, and drops
   duplicates.
2. **Detect anomalies** (`app/pipeline/anomaly.py`): flags transactions that
   are more than 3x an account's median spend, and USD charges on
   domestic-only merchants (e.g. Swiggy, IRCTC, Ola).
3. **Classify** (`app/pipeline/llm.py::classify_batch`): any transaction
   still `Uncategorised` after cleaning is sent to Gemini in batches of 20.
   A batch that fails is marked `llm_failed` on those rows rather than
   failing the whole job.
4. **Narrate** (`app/pipeline/llm.py::generate_narrative`): the job's
   aggregate stats (totals, top merchants, anomaly count) are sent to Gemini
   for a short natural-language summary and an overall risk level. If this
   call fails, the job still completes with the raw stats and
   `risk_level: "unknown"`.

A job only ever ends in `completed` or `failed`. A mid-pipeline exception is
caught, the job is marked `failed` with the error message recorded, and the
exception is re-raised so Celery's own retry/failure bookkeeping still sees it.

## Data model

- **Job**: one row per uploaded file, with status, row counts, timestamps,
  and an error message if it failed.
- **Transaction**: one row per cleaned transaction, with the normalized
  fields, the anomaly flag/reason, and the LLM category (or fallback flag).
- **JobSummary**: one row per completed job, with aggregate spend, top
  merchants, anomaly count, narrative text, and risk level.
