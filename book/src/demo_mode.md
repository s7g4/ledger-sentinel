# Demo Mode

Ledger Sentinel is fully usable with **zero external API keys**. When
`GEMINI_API_KEY` is unset, empty, or missing from your environment, the
pipeline automatically switches to demo mode:

- **Classification** falls back to a small merchant-keyword lookup table
  (`_DEMO_MERCHANT_CATEGORIES` in `app/pipeline/llm.py`). For example,
  `Swiggy` and `Zomato` map to `Food`, `Ola` and `Uber` map to `Transport`.
  Anything unrecognized is categorized `Other`.
- **Narrative generation** falls back to a deterministic, template-based
  summary built directly from the job's stats (total spend, top merchants,
  anomaly count), with a risk level derived from the anomaly count:
  `low` (0), `medium` (1–2), or `high` (3+).

Both fallbacks are pure functions with no network calls, so the same input
always produces the same output. This makes the whole pipeline (clean,
detect, classify, narrate) exercisable in CI and by anyone cloning the repo,
without an account or API key.

## Running the demo

```bash
cp .env.example .env   # leave GEMINI_API_KEY blank
make demo
```

`make demo` brings up the full Docker Compose stack, waits for the API to
report healthy, and runs [`scripts/run_demo.sh`](https://github.com/s7g4/ledger-sentinel/blob/main/scripts/run_demo.sh),
which:

1. Uploads [`sample_data/transactions_sample.csv`](https://github.com/s7g4/ledger-sentinel/blob/main/sample_data/transactions_sample.csv)
   (a small, realistic set of Indian transactions spanning several merchants,
   accounts, and currencies).
2. Polls `/jobs/{id}/status` until the job reaches `completed` or `failed`.
3. Prints the full `/jobs/{id}/results` payload: cleaned transactions,
   flagged anomalies, category breakdown, and the demo-mode narrative.

You can point the script at any other CSV:

```bash
./scripts/run_demo.sh path/to/your_transactions.csv
```

## Switching to live Gemini classification

Set a real key and restart the worker. No code changes required:

```bash
# in .env
GEMINI_API_KEY=your-real-key-here
```

```bash
docker compose up --build worker
```

The dispatch happens once per call, in `classify_batch` and
`generate_narrative` (`app/pipeline/llm.py`): if `settings.demo_mode` is
`True` (i.e. no key), the deterministic path runs; otherwise the real Gemini
model is invoked, with exponential-backoff retries.
