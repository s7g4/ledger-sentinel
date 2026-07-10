# Getting Started

## Prerequisites

- [Docker](https://www.docker.com/) and [Docker Compose](https://docs.docker.com/compose/)

That's the only hard requirement. The app, worker, database, and cache all
run as containers.

## 1. Clone and configure

```bash
git clone https://github.com/s7g4/ledger-sentinel.git
cd ledger-sentinel
cp .env.example .env
```

`GEMINI_API_KEY` in `.env` is **optional**. Leave it blank to run in
[demo mode](./demo_mode.md), or add a real key from
[Google AI Studio](https://aistudio.google.com/app/apikey) to use live Gemini
classification and narration.

## 2. Start the stack

```bash
make run
```

This is equivalent to `docker compose up --build` if you don't have `make`
installed. It brings up:

| Service | URL | Purpose |
|---|---|---|
| API | `http://localhost:8000` | FastAPI backend |
| Swagger UI | `http://localhost:8000/docs` | Interactive API docs |
| Flower | `http://localhost:5555` | Celery task monitoring |

## 3. Run the pipeline end to end

Once the stack is healthy, upload the bundled sample dataset and watch a job
move from `pending` to `completed`:

```bash
./scripts/run_demo.sh
```

Or drive it manually:

```bash
# Upload a CSV
curl -X POST http://localhost:8000/jobs/upload \
  -F "file=@sample_data/transactions_sample.csv"
# => {"job_id": "...", "status": "pending"}

# Poll status
curl http://localhost:8000/jobs/<job_id>/status

# Fetch full results once completed
curl http://localhost:8000/jobs/<job_id>/results
```

See the full request/response shapes in the [API Reference](./api_reference.md).

## 4. Stop the stack

```bash
make down
```
