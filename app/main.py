import os
import shutil
import uuid

from fastapi import FastAPI, File, HTTPException, UploadFile

from app.database import Base, SessionLocal, engine
from app.models import Job, JobSummary, Transaction
from app.tasks import process_csv_job

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Transaction Processing Pipeline")

UPLOAD_DIR = "/tmp/uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)


def _txn_dict(t: Transaction) -> dict:
    return {
        "txn_id": t.txn_id,
        "date": t.date,
        "merchant": t.merchant,
        "amount": t.amount,
        "currency": t.currency,
        "status": t.status,
        "category": t.category,
        "account_id": t.account_id,
        "is_anomaly": t.is_anomaly,
        "anomaly_reason": t.anomaly_reason,
        "llm_category": t.llm_category,
        "llm_failed": t.llm_failed,
    }


@app.post("/jobs/upload", status_code=202)
async def upload_csv(file: UploadFile = File(...)):
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV files are accepted")

    job_id = str(uuid.uuid4())
    dest = os.path.join(UPLOAD_DIR, f"{job_id}.csv")
    with open(dest, "wb") as fh:
        shutil.copyfileobj(file.file, fh)

    db = SessionLocal()
    try:
        db.add(Job(id=job_id, filename=file.filename))
        db.commit()
    finally:
        db.close()

    process_csv_job.delay(job_id, dest)
    return {"job_id": job_id, "status": "pending"}


@app.get("/jobs/{job_id}/status")
def get_status(job_id: str):
    db = SessionLocal()
    try:
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")

        resp = {"job_id": job_id, "status": job.status}
        if job.status == "completed":
            s = db.query(JobSummary).filter(JobSummary.job_id == job_id).first()
            if s:
                resp["summary"] = {
                    "anomaly_count": s.anomaly_count,
                    "risk_level": s.risk_level,
                    "narrative": s.narrative,
                }
        return resp
    finally:
        db.close()


@app.get("/jobs/{job_id}/results")
def get_results(job_id: str):
    db = SessionLocal()
    try:
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        if job.status != "completed":
            return {"status": job.status, "message": "not ready yet"}

        txns = db.query(Transaction).filter(Transaction.job_id == job_id).all()
        s = db.query(JobSummary).filter(JobSummary.job_id == job_id).first()

        breakdown: dict[str, float] = {}
        for t in txns:
            breakdown[t.category] = breakdown.get(t.category, 0.0) + (t.amount or 0.0)

        return {
            "transactions": [_txn_dict(t) for t in txns],
            "anomalies": [_txn_dict(t) for t in txns if t.is_anomaly],
            "category_breakdown": breakdown,
            "summary": {
                "total_spend_inr": s.total_spend_inr,
                "total_spend_usd": s.total_spend_usd,
                "top_merchants": s.top_merchants,
                "anomaly_count": s.anomaly_count,
                "narrative": s.narrative,
                "risk_level": s.risk_level,
            } if s else None,
        }
    finally:
        db.close()


@app.get("/jobs")
def list_jobs(status: str = None):
    db = SessionLocal()
    try:
        q = db.query(Job)
        if status:
            q = q.filter(Job.status == status)
        return [
            {
                "job_id": j.id,
                "filename": j.filename,
                "status": j.status,
                "row_count": j.row_count_raw,
                "created_at": j.created_at.isoformat() if j.created_at else None,
            }
            for j in q.order_by(Job.created_at.desc()).all()
        ]
    finally:
        db.close()
