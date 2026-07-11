import io
from unittest.mock import MagicMock, patch

from app.db.models import Job, JobSummary, Transaction


def _mock_worker_inspect(alive: bool) -> MagicMock:
    mock_inspect = MagicMock()
    mock_inspect.ping.return_value = {"worker@host": {"ok": "pong"}} if alive else None
    return mock_inspect


def test_health_check(client):
    with (
        patch("redis.Redis.ping", return_value=True),
        patch("app.api.routes.celery_app.control.inspect", return_value=_mock_worker_inspect(True)),
    ):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["db"] is True
        assert data["redis"] is True
        assert data["worker"] is True


def test_health_check_reports_degraded_when_redis_down(client):
    with (
        patch("redis.Redis.ping", side_effect=ConnectionError("refused")),
        patch("app.api.routes.celery_app.control.inspect", return_value=_mock_worker_inspect(True)),
    ):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "degraded"
        assert data["db"] is True
        assert data["redis"] is False


def test_health_check_reports_degraded_when_db_down(client):
    with (
        patch("redis.Redis.ping", return_value=True),
        patch("app.api.routes.SessionLocal", side_effect=RuntimeError("db unreachable")),
        patch("app.api.routes.celery_app.control.inspect", return_value=_mock_worker_inspect(True)),
    ):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "degraded"
        assert data["db"] is False
        assert data["redis"] is True


def test_health_check_reports_degraded_when_worker_down(client):
    with (
        patch("redis.Redis.ping", return_value=True),
        patch(
            "app.api.routes.celery_app.control.inspect", return_value=_mock_worker_inspect(False)
        ),
    ):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "degraded"
        assert data["db"] is True
        assert data["redis"] is True
        assert data["worker"] is False


def test_get_results_not_found(client):
    response = client.get("/jobs/non-existent-id/results")
    assert response.status_code == 404


def test_get_results_not_ready(client, db_session):
    job = Job(id="pending-results-job", filename="test.csv", status="processing")
    db_session.add(job)
    db_session.commit()

    response = client.get("/jobs/pending-results-job/results")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "processing"
    assert data["message"] == "not ready yet"


def test_upload_invalid_file_type(client):
    files = {"file": ("test.txt", io.BytesIO(b"dummy content"), "text/plain")}
    response = client.post("/jobs/upload", files=files)
    assert response.status_code == 400
    assert response.json()["detail"] == "Only CSV files are accepted"


def test_upload_rejects_file_over_size_limit(client, tmp_path):
    with (
        patch("app.api.routes.settings.MAX_UPLOAD_SIZE_MB", 0),
        patch("app.api.routes.UPLOAD_DIR", str(tmp_path)),
    ):
        oversized = b"txn_id,amount\n" + b"1,100\n" * 10_000
        files = {"file": ("big.csv", io.BytesIO(oversized), "text/csv")}
        response = client.post("/jobs/upload", files=files)

    assert response.status_code == 413
    assert "upload limit" in response.json()["detail"]
    # The partial file must not be left behind on disk.
    assert list(tmp_path.iterdir()) == []


def test_upload_valid_csv(client, db_session, mock_celery_delay):
    csv_data = "txn_id,date,merchant,amount,currency,status,category,account_id,notes\nTXN001,2024-07-15,Swiggy,150.0,INR,COMPLETED,Food,ACC01,lunch"
    files = {"file": ("test.csv", io.BytesIO(csv_data.encode()), "text/csv")}
    response = client.post("/jobs/upload", files=files)
    assert response.status_code == 202
    data = response.json()
    assert "job_id" in data
    assert data["status"] == "pending"

    job = db_session.query(Job).filter(Job.id == data["job_id"]).first()
    assert job is not None
    assert job.filename == "test.csv"
    assert job.status == "pending"

    mock_celery_delay.assert_called_once()


def test_get_status_not_found(client):
    response = client.get("/jobs/non-existent-id/status")
    assert response.status_code == 404


def test_get_status_completed(client, db_session):
    job = Job(id="completed-job", filename="test.csv", status="completed")
    summary = JobSummary(
        job_id="completed-job",
        total_spend_inr=500.0,
        total_spend_usd=0.0,
        top_merchants=["Swiggy"],
        anomaly_count=0,
        narrative="All looks normal.",
        risk_level="low",
    )
    db_session.add(job)
    db_session.add(summary)
    db_session.commit()

    response = client.get("/jobs/completed-job/status")
    assert response.status_code == 200
    data = response.json()
    assert data["job_id"] == "completed-job"
    assert data["status"] == "completed"
    assert data["summary"]["anomaly_count"] == 0
    assert data["summary"]["risk_level"] == "low"
    assert data["summary"]["narrative"] == "All looks normal."


def test_get_results_completed(client, db_session):
    job = Job(id="results-job", filename="test.csv", status="completed")
    summary = JobSummary(
        job_id="results-job",
        total_spend_inr=150.0,
        total_spend_usd=10.0,
        top_merchants=["Swiggy", "Starbucks"],
        anomaly_count=1,
        narrative="One anomaly flagged.",
        risk_level="medium",
    )
    txn1 = Transaction(
        job_id="results-job",
        txn_id="TXN001",
        date="2024-07-15",
        merchant="Swiggy",
        amount=150.0,
        currency="INR",
        status="COMPLETED",
        category="Food",
        account_id="ACC01",
        is_anomaly=False,
    )
    txn2 = Transaction(
        job_id="results-job",
        txn_id="TXN002",
        date="2024-07-16",
        merchant="Starbucks",
        amount=10.0,
        currency="USD",
        status="COMPLETED",
        category="Food",
        account_id="ACC01",
        is_anomaly=True,
        anomaly_reason="USD charge on domestic merchant",
    )
    db_session.add(job)
    db_session.add(summary)
    db_session.add(txn1)
    db_session.add(txn2)
    db_session.commit()

    response = client.get("/jobs/results-job/results")
    assert response.status_code == 200
    data = response.json()
    assert len(data["transactions"]) == 2
    assert len(data["anomalies"]) == 1
    assert data["category_breakdown"]["Food"] == 160.0
    assert data["summary"]["total_spend_inr"] == 150.0
    assert data["summary"]["total_spend_usd"] == 10.0
    assert data["summary"]["narrative"] == "One anomaly flagged."


def test_list_jobs(client, db_session):
    j1 = Job(id="job1", filename="a.csv", status="completed")
    j2 = Job(id="job2", filename="b.csv", status="pending")
    db_session.add(j1)
    db_session.add(j2)
    db_session.commit()

    response = client.get("/jobs")
    assert response.status_code == 200
    assert len(response.json()) >= 2

    response_filter = client.get("/jobs?status=pending")
    assert response_filter.status_code == 200
    assert all(job["status"] == "pending" for job in response_filter.json())
