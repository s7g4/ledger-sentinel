# Configuration

All configuration is via environment variables, loaded from a `.env` file
(see `app/core/config.py`). Copy `.env.example` to `.env` and adjust as
needed.

| Variable | Required | Description | Example |
|---|---|---|---|
| `DATABASE_URL` | Yes | PostgreSQL connection string | `postgresql://postgres:postgres@db:5432/ledger_sentinel` |
| `REDIS_URL` | Yes | Redis connection string (Celery broker + backend) | `redis://redis:6379/0` |
| `GEMINI_API_KEY` | No | Google Gemini API key. Omit to run in [demo mode](./demo_mode.md). | `AIzaSy...` |
| `UPLOAD_DIR` | No (default `./uploads`) | Where uploaded CSVs are written before processing | `/app/uploads` |
| `MAX_UPLOAD_SIZE_MB` | No (default `25`) | Rejects uploads larger than this many megabytes | `50` |
| `LOG_LEVEL` | No (default `INFO`) | Python logging level | `DEBUG` |
| `API_KEY` | No | Requires this value as the `X-API-Key` header on job-related routes. Unset keeps the API open. | `a-long-random-secret` |

## Authentication

Auth is opt-in. Leaving `API_KEY` unset keeps every route open, which is
the default and matches the zero-config demo experience. Setting it
requires clients to send a matching `X-API-Key` header on `/jobs/upload`,
`/jobs/{id}/status`, `/jobs/{id}/results`, and `/jobs`; `/health` stays
open either way, since health probes typically run unauthenticated.

```bash
curl -H "X-API-Key: your-secret" http://localhost:8000/jobs
```

This is a single shared key, not per-user accounts: anyone holding it can
see every job. That's enough for a single operator or a small trusted team;
see [`SECURITY.md`](https://github.com/s7g4/ledger-sentinel/blob/main/SECURITY.md)
for what it doesn't cover.

## Docker Compose services

`docker-compose.yml` defines five services:

- **db**: PostgreSQL 15, with a healthcheck gating startup of dependents.
- **redis**: Redis 7, also healthchecked.
- **api**: the FastAPI app, running Alembic migrations before `uvicorn` starts.
- **worker**: the Celery worker (`--concurrency=2` by default).
- **flower**: the Celery monitoring dashboard on port `5555`.

All of `api`, `worker`, and `flower` read the same `.env` file, so a single
source of truth configures the whole stack.

## Database migrations

Schema changes are managed with Alembic (`alembic/versions/`). The `api`
container runs `alembic upgrade head` automatically on startup, so there's
no manual migration step for local development. To create a new migration
after changing `app/db/models.py`:

```bash
alembic revision --autogenerate -m "describe the change"
```
