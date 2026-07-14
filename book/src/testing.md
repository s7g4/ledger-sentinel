# Testing

The test suite covers the full pipeline: cleaning, anomaly detection, both
the live-Gemini and demo-mode code paths, the Celery worker end to end, the
API layer, and error-handling branches, at 99% statement coverage.

## Running tests locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt

make test          # pytest
make test-cov       # pytest with a coverage report (term + HTML in htmlcov/)
make lint            # ruff check
make format-check    # ruff format --check
make type-check      # mypy
make audit           # pip-audit against requirements.txt/requirements-dev.txt
```

All five also run in CI on every push and pull request (`.github/workflows/ci.yml`).

## Test layout

| File | Covers |
|---|---|
| `tests/test_pipeline.py` | Cleaning, anomaly detection (including the empty-batch edge case), and both classification/narrative code paths: live Gemini (mocked) and demo mode. |
| `tests/test_worker.py` | `process_csv_job` end to end: a full demo-mode run, missing-job and missing-file failure handling, classification/narrative failure fallbacks, uploaded-file cleanup, and the idempotency guard against task redelivery. |
| `tests/test_api.py` | Every route, including health-check degraded states (DB, Redis, and worker liveness independently), the upload size limit, and not-found/not-ready branches. |
| `tests/test_auth.py` | The optional `API_KEY` dependency: open by default, rejects missing/wrong keys once configured, accepts the correct one, and confirms `/health` stays open regardless. |
| `tests/test_database.py` | SQLAlchemy model creation and relationships. |
| `tests/test_migrations.py` | A full `alembic upgrade head` / `downgrade base` / `upgrade head` round trip against a throwaway SQLite database. |

## Why the tests mock the LLM client, not the pipeline

`app.pipeline.llm._get_model()` is patched directly in tests that exercise
the live-Gemini path, rather than mocking `classify_batch`/`generate_narrative`
themselves. That keeps the retry logic, JSON-fence stripping, and response
parsing under real test coverage; only the network call to Google's API is
replaced. The demo-mode path needs no mocking at all, since it's a pure
function with no external dependencies (see [Demo Mode](./demo_mode.md)).

## Known edge case: empty anomaly batches

`detect_anomalies` has a regression test for a subtle pandas gotcha: if
**zero** transactions in a batch trigger the "3x median spend" rule (the
common case for any clean dataset), `pandas.Series.map()` on that empty
selection skips invoking the formatter function and keeps the original
numeric dtype, which then fails when concatenated with a string literal.
The fix formats over the full column first, then masks the result, so the
dtype is always consistent. See `app/pipeline/anomaly.py` and the
`test_detect_anomalies_with_zero_anomalies_does_not_crash` test in
`tests/test_pipeline.py`.
