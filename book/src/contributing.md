# Contributing

## Local setup

```bash
git clone https://github.com/s7g4/ledger-sentinel.git
cd ledger-sentinel
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
pre-commit install
```

## Before opening a PR

```bash
make lint            # ruff check
make format-check    # ruff format --check
make type-check       # mypy
make test             # pytest
make audit            # pip-audit against requirements.txt/requirements-dev.txt
```

All five run in CI (`.github/workflows/ci.yml`) on every push and pull
request, along with a Docker build check. `pre-commit` runs the same
lint/format checks automatically on `git commit`.

## Code layout

See [Architecture](./architecture.md) for what lives where. A few
conventions worth knowing:

- Pipeline stages (`app/pipeline/`) are pure functions over a
  `pandas.DataFrame`, with no I/O and no database access. This is what makes
  them easy to unit test in isolation (see `tests/test_pipeline.py`).
- The Celery task in `app/tasks/worker.py` is the only place that wires the
  pipeline stages together with database persistence.
- New response shapes go in `app/schemas/responses.py` as Pydantic models.
  Routes should return typed models, not raw dicts, wherever FastAPI's
  `response_model` can express the shape.

## Adding a new anomaly rule or classification category

- Anomaly rules live in `app/pipeline/anomaly.py` as vectorized pandas
  operations over the whole DataFrame. Avoid `iterrows()`, which doesn't
  scale past a few hundred rows.
- New categories need to be added to both `VALID_CATEGORIES` and, if you
  want demo mode to recognize the relevant merchants without a real API key,
  `_DEMO_MERCHANT_CATEGORIES` in `app/pipeline/llm.py`.

## Building this book locally

```bash
cargo install mdbook
mdbook serve book --open
```
