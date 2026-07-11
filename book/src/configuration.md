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
