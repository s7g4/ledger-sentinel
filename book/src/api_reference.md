# API Reference

Base URL (Docker Compose default): `http://localhost:8000`.
Interactive Swagger UI is always available at `/docs`.

## `POST /jobs/upload`

Upload a CSV file to start a processing job.

- **Content-Type:** `multipart/form-data`, field name `file`
- **Success (`202 Accepted`):**
  ```json
  { "job_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6", "status": "pending" }
  ```
- **Error (`400 Bad Request`)** if the file doesn't end in `.csv`:
  ```json
  { "detail": "Only CSV files are accepted" }
  ```

## `GET /jobs/{job_id}/status`

Lightweight status check with a brief summary once completed.

- **Pending/processing (`200 OK`):**
  ```json
  { "job_id": "...", "status": "processing", "summary": null }
  ```
- **Completed (`200 OK`):**
  ```json
  {
    "job_id": "...",
    "status": "completed",
    "summary": {
      "anomaly_count": 2,
      "risk_level": "medium",
      "narrative": "Total spend includes 5000 INR and 120 USD. Two anomalies were flagged."
    }
  }
  ```
- **Error (`404 Not Found`)** if `job_id` doesn't exist:
  ```json
  { "detail": "Job not found" }
  ```

## `GET /jobs/{job_id}/results`

Full results: cleaned transactions, flagged anomalies, category breakdown,
and the full summary.

- **Completed (`200 OK`):**
  ```json
  {
    "transactions": [
      {
        "txn_id": "TXN001",
        "date": "2024-07-15",
        "merchant": "Swiggy",
        "amount": 150.0,
        "currency": "INR",
        "status": "COMPLETED",
        "category": "Food",
        "account_id": "ACC01",
        "is_anomaly": false,
        "anomaly_reason": null,
        "llm_category": null,
        "llm_failed": false
      }
    ],
    "anomalies": [],
    "category_breakdown": { "Food": 150.0 },
    "summary": {
      "total_spend_inr": 150.0,
      "total_spend_usd": 0.0,
      "top_merchants": ["Swiggy"],
      "anomaly_count": 0,
      "narrative": "All spend looks normal.",
      "risk_level": "low"
    }
  }
  ```
- **Not ready yet (`200 OK`):**
  ```json
  { "status": "processing", "message": "not ready yet" }
  ```
- **Error (`404 Not Found`)** if `job_id` doesn't exist.

## `GET /jobs`

List all jobs, optionally filtered by status.

- **Query params:** `status` (optional), one of `pending`, `processing`,
  `completed`, `failed`.
- **Success (`200 OK`):**
  ```json
  [
    {
      "job_id": "...",
      "filename": "transactions.csv",
      "status": "completed",
      "row_count": 97,
      "created_at": "2026-06-25T18:41:49.123456"
    }
  ]
  ```

## `GET /health`

Liveness/readiness check. Verifies both the database and Redis are
reachable.

- **Success (`200 OK`):**
  ```json
  { "status": "ok", "db": true, "redis": true }
  ```
- **Degraded (`200 OK`)**, when one or both dependencies are unreachable:
  ```json
  { "status": "degraded", "db": true, "redis": false }
  ```
