# Transaction Processing Pipeline API Documentation

This document describes the REST API endpoints available in the AI-Powered Transaction Processing Pipeline.

## Base URL

By default, when running via Docker Compose, the API is available at:
`http://localhost:8000`

---

## Endpoints

### 1. Upload CSV
Upload a CSV file containing transactions to initiate a processing job.

* **URL:** `/jobs/upload`
* **Method:** `POST`
* **Content-Type:** `multipart/form-data`
* **Request Body:**
  * `file`: The CSV file to upload.
* **Success Response:**
  * **Code:** `202 Accepted`
  * **Content:**
    ```json
    {
      "job_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
      "status": "pending"
    }
    ```
* **Error Response:**
  * **Code:** `400 Bad Request` (If the uploaded file is not a `.csv` file)
  * **Content:**
    ```json
    {
      "detail": "Only CSV files are accepted"
    }
    ```

---

### 2. Get Job Status
Retrieve the status of a specific processing job, including brief summary stats if completed.

* **URL:** `/jobs/{job_id}/status`
* **Method:** `GET`
* **URL Params:**
  * `job_id=[string]` (Required)
* **Success Response (Pending/Processing):**
  * **Code:** `200 OK`
  * **Content:**
    ```json
    {
      "job_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
      "status": "processing",
      "summary": null
    }
    ```
* **Success Response (Completed):**
  * **Code:** `200 OK`
  * **Content:**
    ```json
    {
      "job_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
      "status": "completed",
      "summary": {
        "anomaly_count": 2,
        "risk_level": "medium",
        "narrative": "Total spend includes 5000 INR and 120 USD. Two anomalies were flagged: a USD charge at Swiggy and a 3x median transaction."
      }
    }
    ```
* **Error Response:**
  * **Code:** `404 Not Found` (If job_id does not exist)
  * **Content:**
    ```json
    {
      "detail": "Job not found"
    }
    ```

---

### 3. Get Job Results
Retrieve the detailed processing results, including cleaned transactions, anomalies, category breakdown, and full summary.

* **URL:** `/jobs/{job_id}/results`
* **Method:** `GET`
* **URL Params:**
  * `job_id=[string]` (Required)
* **Success Response (Completed):**
  * **Code:** `200 OK`
  * **Content:**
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
        },
        {
          "txn_id": "TXN002",
          "date": "2024-07-16",
          "merchant": "Swiggy",
          "amount": 10.0,
          "currency": "USD",
          "status": "COMPLETED",
          "category": "Food",
          "account_id": "ACC01",
          "is_anomaly": true,
          "anomaly_reason": "USD charge on a domestic-only merchant",
          "llm_category": "Food",
          "llm_failed": false
        }
      ],
      "anomalies": [
        {
          "txn_id": "TXN002",
          "date": "2024-07-16",
          "merchant": "Swiggy",
          "amount": 10.0,
          "currency": "USD",
          "status": "COMPLETED",
          "category": "Food",
          "account_id": "ACC01",
          "is_anomaly": true,
          "anomaly_reason": "USD charge on a domestic-only merchant",
          "llm_category": "Food",
          "llm_failed": false
        }
      ],
      "category_breakdown": {
        "Food": 160.0
      },
      "summary": {
        "total_spend_inr": 150.0,
        "total_spend_usd": 10.0,
        "top_merchants": ["Swiggy"],
        "anomaly_count": 1,
        "narrative": "One Swiggy transaction was flagged as an anomaly due to USD billing.",
        "risk_level": "medium"
      }
    }
    ```
* **Success Response (Not Ready):**
  * **Code:** `200 OK`
  * **Content:**
    ```json
    {
      "status": "processing",
      "message": "not ready yet"
    }
    ```
* **Error Response:**
  * **Code:** `404 Not Found` (If job_id does not exist)
  * **Content:**
    ```json
    {
      "detail": "Job not found"
    }
    ```

---

### 4. List Jobs
List all uploaded jobs, with optional filtering by status.

* **URL:** `/jobs`
* **Method:** `GET`
* **Query Params:**
  * `status=[string]` (Optional. Filter by `pending`, `processing`, `completed`, or `failed`)
* **Success Response:**
  * **Code:** `200 OK`
  * **Content:**
    ```json
    [
      {
        "job_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
        "filename": "transactions.csv",
        "status": "completed",
        "row_count": 97,
        "created_at": "2026-06-25T18:41:49.123456"
      }
    ]
    ```

---

### 5. Health Check
Retrieve the current system health status, validating connections to PostgreSQL and Redis.

* **URL:** `/health`
* **Method:** `GET`
* **Success Response:**
  * **Code:** `200 OK`
  * **Content:**
    ```json
    {
      "status": "ok",
      "db": true,
      "redis": true
    }
    ```
