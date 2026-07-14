import os
import uuid

import redis as redis_lib
import structlog
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import text

from app.core.auth import require_api_key
from app.core.config import settings
from app.db.database import SessionLocal
from app.db.models import Job, JobSummary, Transaction
from app.schemas.responses import (
    HealthResponse,
    JobListItem,
    JobResultsResponse,
    JobStatusResponse,
    JobUploadResponse,
    SummaryBrief,
    SummaryFull,
    TransactionOut,
)
from app.tasks.celery_app import celery_app
from app.tasks.worker import process_csv_job

logger = structlog.get_logger()

router = APIRouter()

# Uploads land on a volume-mounted path so they survive container restarts.
# In docker-compose this maps to a named volume; locally it's relative to CWD.
UPLOAD_DIR = settings.UPLOAD_DIR
os.makedirs(UPLOAD_DIR, exist_ok=True)

_UPLOAD_CHUNK_SIZE = 1024 * 1024  # 1 MB


def _txn_out(t: Transaction) -> TransactionOut:
    return TransactionOut(
        txn_id=t.txn_id,
        date=t.date,
        merchant=t.merchant,
        amount=t.amount,
        currency=t.currency,
        status=t.status,
        category=t.category,
        account_id=t.account_id,
        is_anomaly=t.is_anomaly,
        anomaly_reason=t.anomaly_reason,
        llm_category=t.llm_category,
        llm_failed=t.llm_failed,
    )


@router.post(
    "/jobs/upload",
    status_code=202,
    response_model=JobUploadResponse,
    dependencies=[Depends(require_api_key)],
)
def upload_csv(file: UploadFile = File(...)):  # noqa: B008
    if not file.filename or not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV files are accepted")

    job_id = str(uuid.uuid4())
    dest = os.path.join(UPLOAD_DIR, f"{job_id}.csv")
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    written = 0
    try:
        with open(dest, "wb") as fh:
            while chunk := file.file.read(_UPLOAD_CHUNK_SIZE):
                written += len(chunk)
                if written > max_bytes:
                    raise HTTPException(
                        status_code=413,
                        detail=f"File exceeds the {settings.MAX_UPLOAD_SIZE_MB}MB upload limit",
                    )
                fh.write(chunk)
    except HTTPException:
        os.remove(dest)
        raise

    with SessionLocal() as db:
        db.add(Job(id=job_id, filename=file.filename))
        db.commit()

    process_csv_job.delay(job_id, dest)
    logger.info("job_enqueued", job_id=job_id, filename=file.filename)
    return JobUploadResponse(job_id=job_id)


@router.get(
    "/jobs/{job_id}/status",
    response_model=JobStatusResponse,
    dependencies=[Depends(require_api_key)],
)
def get_status(job_id: str):
    with SessionLocal() as db:
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")

        resp = JobStatusResponse(job_id=job_id, status=job.status)
        if job.status == "completed":
            s = db.query(JobSummary).filter(JobSummary.job_id == job_id).first()
            if s:
                resp.summary = SummaryBrief(
                    anomaly_count=s.anomaly_count,
                    risk_level=s.risk_level,
                    narrative=s.narrative,
                )
        return resp


@router.get("/jobs/{job_id}/results", dependencies=[Depends(require_api_key)])
def get_results(job_id: str):
    with SessionLocal() as db:
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        if job.status != "completed":
            return {"status": job.status, "message": "not ready yet"}

        txns = db.query(Transaction).filter(Transaction.job_id == job_id).all()
        s = db.query(JobSummary).filter(JobSummary.job_id == job_id).first()

        breakdown: dict[str, float] = {}
        for t in txns:
            cat = t.category or "Uncategorised"
            breakdown[cat] = breakdown.get(cat, 0.0) + (t.amount or 0.0)

        return JobResultsResponse(
            transactions=[_txn_out(t) for t in txns],
            anomalies=[_txn_out(t) for t in txns if t.is_anomaly],
            category_breakdown=breakdown,
            summary=SummaryFull(
                total_spend_inr=s.total_spend_inr,
                total_spend_usd=s.total_spend_usd,
                top_merchants=s.top_merchants,
                anomaly_count=s.anomaly_count,
                narrative=s.narrative,
                risk_level=s.risk_level,
            )
            if s
            else None,
        )


@router.get("/jobs", response_model=list[JobListItem], dependencies=[Depends(require_api_key)])
def list_jobs(status: str | None = Query(default=None)):
    with SessionLocal() as db:
        q = db.query(Job)
        if status:
            q = q.filter(Job.status == status)
        return [
            JobListItem(
                job_id=j.id,
                filename=j.filename,
                status=j.status,
                row_count=j.row_count_raw,
                created_at=j.created_at.isoformat() if j.created_at else None,
            )
            for j in q.order_by(Job.created_at.desc()).all()
        ]


@router.get("/health", response_model=HealthResponse)
def health_check():
    db_ok = False
    redis_ok = False
    worker_ok = False

    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
            db_ok = True
    except Exception:
        pass

    try:
        r = redis_lib.from_url(settings.REDIS_URL)
        r.ping()
        redis_ok = True
    except Exception:
        pass

    try:
        # Short, bounded timeout: this is a liveness probe, not a guarantee
        # every worker replied. An empty/None result means no worker
        # answered in time, which is exactly the "dead fleet" case we want
        # /health to surface instead of silently reporting "ok".
        pings = celery_app.control.inspect(timeout=0.5).ping()
        worker_ok = bool(pings)
    except Exception:
        pass

    return HealthResponse(
        status="ok" if (db_ok and redis_ok and worker_ok) else "degraded",
        db=db_ok,
        redis=redis_ok,
        worker=worker_ok,
    )
