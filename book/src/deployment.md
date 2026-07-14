# Deployment

The `docker-compose.yml` in this repo is tuned for local development: the
API container runs `uvicorn --reload` and depends on `.env` files sitting
next to the compose file. Keep that setup for demos and local work; for a
real deployment, a few things change.

## Production checklist

- **Drop `--reload`.** It watches the filesystem and reloads on every file
  change, which is wasted overhead (and a minor attack surface) outside
  development. Run `uvicorn app.main:app --host 0.0.0.0 --port 8000` instead,
  optionally behind Gunicorn with `uvicorn.workers.UvicornWorker` for
  multi-process concurrency.
- **Use managed Postgres and Redis** rather than the containers in
  `docker-compose.yml`. Point `DATABASE_URL` and `REDIS_URL` at them.
- **Run migrations as a release step**, not inside the API container's
  startup command. `alembic upgrade head` should run once before the new
  API version receives traffic, so a crash-looping container doesn't retry
  migrations indefinitely.
- **Scale the worker independently from the API.** They have different
  resource profiles (the worker does the CPU/IO-heavy pipeline work), and
  most platforms let you deploy `app.tasks.celery_app` as its own
  service/process with its own replica count.
- **Set a real `GEMINI_API_KEY`** as a secret, not a plain environment
  variable, if your platform distinguishes the two.
- **Set `API_KEY`.** It's unset (open) by default to keep the zero-config
  demo experience; a real deployment should set it before going live. See
  [Authentication](./configuration.md#authentication) and
  [`SECURITY.md`](https://github.com/s7g4/ledger-sentinel/blob/main/SECURITY.md)
  for what this single-shared-key scheme does and doesn't cover.

## Where this fits on common platforms

Ledger Sentinel is a standard four-process app (API, worker, Postgres,
Redis), so it maps cleanly onto any platform that supports Docker containers
plus a managed Postgres/Redis add-on:

- **Render**: a Web Service for the API, a Background Worker for Celery,
  and the managed Postgres/Redis add-ons, all pointed at the same repo with
  different start commands.
- **Railway**: similar shape, one service per container in
  `docker-compose.yml`, using Railway's Postgres/Redis plugins.
- **Fly.io**: deploy the API and worker as separate `fly.toml` apps (or
  processes within one app), with a Fly Postgres and Upstash Redis instance.

None of these require code changes beyond the checklist above. Every
platform-specific difference is expressed through the environment variables
in [Configuration](./configuration.md), not through code.

## Running without Gemini in production

Demo mode isn't just for local trials. If `GEMINI_API_KEY` is left unset in
a deployed environment, the app still processes uploads correctly using the
deterministic fallback classifier and narrative generator. This is a
legitimate (if less rich) way to run the pipeline in cost-sensitive or
offline environments. See [Demo Mode](./demo_mode.md).
