from app.db.models import Job, JobSummary, Transaction


def test_database_models(db_session):
    # Test Job creation
    job = Job(id="db-test-job", filename="test.csv", status="pending")
    db_session.add(job)
    db_session.commit()

    db_job = db_session.query(Job).filter(Job.id == "db-test-job").first()
    assert db_job is not None
    assert db_job.filename == "test.csv"

    # Test Transaction creation with relationship/ForeignKey
    txn = Transaction(
        job_id="db-test-job",
        txn_id="TXN01",
        amount=10.0,
        currency="INR",
        is_anomaly=False,
    )
    db_session.add(txn)
    db_session.commit()

    db_txn = db_session.query(Transaction).filter(Transaction.txn_id == "TXN01").first()
    assert db_txn is not None
    assert db_txn.job_id == "db-test-job"

    # Test JobSummary creation
    summary = JobSummary(
        job_id="db-test-job",
        total_spend_inr=10.0,
        anomaly_count=0,
        risk_level="low",
    )
    db_session.add(summary)
    db_session.commit()

    db_summary = db_session.query(JobSummary).filter(JobSummary.job_id == "db-test-job").first()
    assert db_summary is not None
    assert db_summary.total_spend_inr == 10.0
