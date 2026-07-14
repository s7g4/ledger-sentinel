#!/usr/bin/env bash
# Uploads the sample dataset to a running ledger-sentinel instance, polls the
# job to completion, and prints the final results. Works with or without a
# GEMINI_API_KEY configured: no LLM key required to see the full pipeline run.
# If the instance has API_KEY set, export it here too so the requests below
# aren't rejected with 401.
set -euo pipefail

API_URL="${API_URL:-http://localhost:8000}"
CSV_PATH="${1:-sample_data/transactions_sample.csv}"
AUTH_HEADER=()
if [[ -n "${API_KEY:-}" ]]; then
  AUTH_HEADER=(-H "X-API-Key: ${API_KEY}")
fi

if [[ ! -f "$CSV_PATH" ]]; then
  echo "error: sample CSV not found at $CSV_PATH" >&2
  exit 1
fi

echo "==> Uploading $CSV_PATH to $API_URL/jobs/upload"
JOB_ID=$(curl -sf -X POST "$API_URL/jobs/upload" "${AUTH_HEADER[@]}" -F "file=@${CSV_PATH}" \
  | python3 -c 'import sys, json; print(json.load(sys.stdin)["job_id"])')
echo "==> Job ID: $JOB_ID"

echo "==> Polling for completion"
for _ in $(seq 1 60); do
  STATUS=$(curl -sf "$API_URL/jobs/$JOB_ID/status" "${AUTH_HEADER[@]}" \
    | python3 -c 'import sys, json; print(json.load(sys.stdin)["status"])')
  echo "    status: $STATUS"
  if [[ "$STATUS" == "completed" || "$STATUS" == "failed" ]]; then
    break
  fi
  sleep 2
done

if [[ "$STATUS" != "completed" ]]; then
  echo "error: job did not complete (last status: $STATUS)" >&2
  exit 1
fi

echo "==> Results:"
curl -sf "$API_URL/jobs/$JOB_ID/results" "${AUTH_HEADER[@]}" | python3 -m json.tool
