import contextlib
import os
from unittest.mock import patch

import pandas as pd

from app.core.config import settings
from app.db.models import Job, JobSummary, Transaction
from app.tasks.worker import process_csv_job


def _write_csv(tmp_path, rows: dict) -> str:
    path = tmp_path / "job.csv"
    pd.DataFrame(rows).to_csv(path, index=False)
    return str(path)


def test_process_csv_job_demo_mode_end_to_end(db_session, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", None)

    job = Job(id="worker-job-demo", filename="in.csv", status="pending")
    db_session.add(job)
    db_session.commit()

    csv_path = _write_csv(
        tmp_path,
        {
            "txn_id": ["TXN1", "TXN2"],
            "date": ["15-07-2024", "16-07-2024"],
            "merchant": ["Swiggy", "Swiggy"],
            "amount": ["100", "1000"],
            "currency": ["INR", "USD"],
            "status": ["completed", "completed"],
            "category": ["", ""],
            "account_id": ["ACC01", "ACC01"],
            "notes": ["", ""],
        },
    )

    process_csv_job.run("worker-job-demo", csv_path)

    db_session.expire_all()
    updated_job = db_session.query(Job).filter(Job.id == "worker-job-demo").first()
    assert updated_job.status == "completed"
    assert updated_job.row_count_raw == 2
    assert updated_job.row_count_clean == 2

    txns = db_session.query(Transaction).filter(Transaction.job_id == "worker-job-demo").all()
    assert len(txns) == 2
    categories = {t.txn_id: t.category for t in txns}
    assert categories["TXN1"] == "Food"
    assert categories["TXN2"] == "Food"

    # TXN2 is a USD charge on Swiggy, a domestic-only merchant -> anomaly.
    anomalies = [t for t in txns if t.is_anomaly]
    assert len(anomalies) == 1
    assert anomalies[0].txn_id == "TXN2"

    summary = db_session.query(JobSummary).filter(JobSummary.job_id == "worker-job-demo").first()
    assert summary is not None
    assert summary.anomaly_count == 1
    assert "[Demo mode]" in summary.narrative


def test_process_csv_job_deletes_uploaded_file_on_success(db_session, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", None)

    job = Job(id="worker-job-cleanup", filename="in.csv", status="pending")
    db_session.add(job)
    db_session.commit()

    csv_path = _write_csv(
        tmp_path,
        {
            "txn_id": ["TXN1"],
            "date": ["15-07-2024"],
            "merchant": ["Swiggy"],
            "amount": ["100"],
            "currency": ["INR"],
            "status": ["completed"],
            "category": [""],
            "account_id": ["ACC01"],
            "notes": [""],
        },
    )

    assert os.path.exists(csv_path)
    process_csv_job.run("worker-job-cleanup", csv_path)
    assert not os.path.exists(csv_path)


def test_process_csv_job_deletes_uploaded_file_on_failure(db_session, tmp_path):
    job = Job(id="worker-job-cleanup-fail", filename="in.csv", status="pending")
    db_session.add(job)
    db_session.commit()

    csv_path = _write_csv(
        tmp_path,
        {
            "txn_id": ["TXN1"],
            "date": ["15-07-2024"],
            "merchant": ["Swiggy"],
            "amount": ["100"],
            "currency": ["INR"],
            "status": ["completed"],
            "category": [""],
            "account_id": ["ACC01"],
            "notes": [""],
        },
    )

    assert os.path.exists(csv_path)
    with (
        patch("app.tasks.worker.clean_csv", side_effect=RuntimeError("boom")),
        contextlib.suppress(RuntimeError),
    ):
        process_csv_job.run("worker-job-cleanup-fail", csv_path)

    assert not os.path.exists(csv_path)
    db_session.expire_all()
    updated_job = db_session.query(Job).filter(Job.id == "worker-job-cleanup-fail").first()
    assert updated_job.status == "failed"


def test_process_csv_job_marks_job_failed_on_missing_file(db_session):
    job = Job(id="worker-job-missing-file", filename="missing.csv", status="pending")
    db_session.add(job)
    db_session.commit()

    with contextlib.suppress(FileNotFoundError):
        process_csv_job.run("worker-job-missing-file", "/nonexistent/path.csv")

    db_session.expire_all()
    updated_job = db_session.query(Job).filter(Job.id == "worker-job-missing-file").first()
    assert updated_job.status == "failed"
    assert updated_job.error_message


def test_process_csv_job_no_op_when_job_not_found(db_session):
    # Should log and return cleanly rather than raise when the job row is gone.
    process_csv_job.run("does-not-exist", "/nonexistent/path.csv")


def test_process_csv_job_skips_reprocessing_completed_job(db_session, tmp_path):
    # Simulates Celery redelivering the task after it already completed
    # successfully (e.g. worker killed after commit but before broker ack).
    job = Job(id="worker-job-already-done", filename="in.csv", status="completed")
    db_session.add(job)
    db_session.add(
        Transaction(job_id="worker-job-already-done", txn_id="TXN1", amount=100.0, currency="INR")
    )
    db_session.commit()

    csv_path = _write_csv(
        tmp_path,
        {
            "txn_id": ["TXN2"],
            "date": ["15-07-2024"],
            "merchant": ["Swiggy"],
            "amount": ["100"],
            "currency": ["INR"],
            "status": ["completed"],
            "category": [""],
            "account_id": ["ACC01"],
            "notes": [""],
        },
    )

    process_csv_job.run("worker-job-already-done", csv_path)

    db_session.expire_all()
    txns = (
        db_session.query(Transaction).filter(Transaction.job_id == "worker-job-already-done").all()
    )
    # No duplicate/second-pass rows: only the original transaction remains.
    assert len(txns) == 1
    assert txns[0].txn_id == "TXN1"
    # The redelivered file is still cleaned up even though it wasn't processed.
    assert not os.path.exists(csv_path)


def test_process_csv_job_falls_back_when_classification_fails(db_session, tmp_path):
    job = Job(id="worker-job-classify-fail", filename="in.csv", status="pending")
    db_session.add(job)
    db_session.commit()

    csv_path = _write_csv(
        tmp_path,
        {
            "txn_id": ["TXN1"],
            "date": ["15-07-2024"],
            "merchant": ["Unknown Shop"],
            "amount": ["50"],
            "currency": ["INR"],
            "status": ["completed"],
            "category": [""],
            "account_id": ["ACC01"],
            "notes": [""],
        },
    )

    with patch("app.tasks.worker.classify_batch", side_effect=RuntimeError("LLM down")):
        process_csv_job.run("worker-job-classify-fail", csv_path)

    db_session.expire_all()
    updated_job = db_session.query(Job).filter(Job.id == "worker-job-classify-fail").first()
    assert updated_job.status == "completed"

    txn = (
        db_session.query(Transaction)
        .filter(Transaction.job_id == "worker-job-classify-fail")
        .first()
    )
    assert txn.llm_failed is True
    assert txn.category == "Uncategorised"


def test_process_csv_job_falls_back_when_narrative_fails(db_session, tmp_path):
    job = Job(id="worker-job-narrative-fail", filename="in.csv", status="pending")
    db_session.add(job)
    db_session.commit()

    csv_path = _write_csv(
        tmp_path,
        {
            "txn_id": ["TXN1"],
            "date": ["15-07-2024"],
            "merchant": ["Swiggy"],
            "amount": ["50"],
            "currency": ["INR"],
            "status": ["completed"],
            "category": ["Food"],
            "account_id": ["ACC01"],
            "notes": [""],
        },
    )

    with patch("app.tasks.worker.generate_narrative", side_effect=RuntimeError("LLM down")):
        process_csv_job.run("worker-job-narrative-fail", csv_path)

    db_session.expire_all()
    updated_job = db_session.query(Job).filter(Job.id == "worker-job-narrative-fail").first()
    assert updated_job.status == "completed"

    summary = (
        db_session.query(JobSummary)
        .filter(JobSummary.job_id == "worker-job-narrative-fail")
        .first()
    )
    assert summary is not None
    assert summary.narrative == ""
    assert summary.risk_level == "unknown"
