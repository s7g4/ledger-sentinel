# Ledger Sentinel

Ledger Sentinel is an asynchronous financial transaction processing backend.
It ingests raw CSV files, cleans and normalizes the data, runs rules-based
anomaly detection, classifies transactions with an LLM, and produces a
narrative spend summary, all without blocking the client that uploaded the
file.

It's built with **FastAPI**, **Celery**, **Redis**, and **PostgreSQL**, and
integrates with the **Google Gemini** API for classification and narrative
generation.

## What it does

1. **Ingests** a CSV of raw transactions over HTTP and immediately hands the
   job to a background worker, so uploads never block on processing time.
2. **Cleans** the data: normalizes three different date formats, strips
   currency symbols, deduplicates transactions, and fills in missing IDs.
3. **Flags anomalies** using two rules: a transaction that's more than 3x an
   account's median spend, and a USD charge on a merchant that should only
   ever bill domestically.
4. **Classifies** any transaction that arrives without a category, using
   Gemini in batches to stay within a reasonable request budget.
5. **Narrates** the run: a short natural-language summary of total spend,
   top merchants, and an overall risk level.

## Try it without an API key

Ledger Sentinel ships with a **demo mode**: if no `GEMINI_API_KEY` is
configured, a deterministic rule-based classifier and narrative generator
stand in for Gemini. The full pipeline (upload, clean, detect, classify,
summarize) works end to end with zero external API calls. See
[Demo Mode](./demo_mode.md) to try it in under a minute.

## Where to go next

- New to the project? Start with [Getting Started](./getting_started.md).
- Want to see it work immediately? Jump to [Demo Mode](./demo_mode.md).
- Curious how the pieces fit together? See [Architecture](./architecture.md).
- Integrating against the API? See the [API Reference](./api_reference.md).
