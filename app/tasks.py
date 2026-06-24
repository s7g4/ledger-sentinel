import logging
from datetime import datetime

import pandas as pd
from app.celery_app import celery_app
from app.database import SessionLocal
from app.models import Job, JobSummary, Transaction
from app.pipeline.anomaly import detect_anomalies
from app.pipeline.cleaner import clean_csv
from app.pipeline.llm import classify_batch, generate_narrative

logger = logging.getLogger(__name__)

_BATCH_SIZE = 20


@celery_app.task(bind=True)
def process_csv_job(self, job_id: str, filepath: str):
    db = SessionLocal()
    try:
        job = db.query(Job).filter(Job.id == job_id).first()
        job.status = "processing"
        db.commit()

        df = pd.read_csv(filepath, dtype=str)
        job.row_count_raw = len(df)

        df = clean_csv(df)
        df = detect_anomalies(df)
        job.row_count_clean = len(df)

        df["llm_category"] = None
        df["llm_failed"] = False

        uncategorised = df[df["category"] == "Uncategorised"]
        for i in range(0, len(uncategorised), _BATCH_SIZE):
            batch = uncategorised.iloc[i: i + _BATCH_SIZE]
            txns = batch[["txn_id", "merchant", "amount", "currency", "notes"]].to_dict("records")
            try:
                results = classify_batch(txns)
                for txn_id, cat in results.items():
                    mask = df["txn_id"] == txn_id
                    df.loc[mask, "llm_category"] = cat
                    df.loc[mask, "category"] = cat
            except Exception:
                logger.warning("LLM classification failed for batch at offset %d", i)
                df.loc[batch.index, "llm_failed"] = True

        for _, row in df.iterrows():
            db.add(Transaction(
                job_id=job_id,
                txn_id=row["txn_id"],
                date=row.get("date") or "",
                merchant=row.get("merchant") or "",
                amount=float(row["amount"]),
                currency=row.get("currency") or "",
                status=row.get("status") or "",
                category=row.get("category") or "Uncategorised",
                account_id=row.get("account_id") or "",
                is_anomaly=bool(row["is_anomaly"]),
                anomaly_reason=row.get("anomaly_reason") or None,
                llm_category=row.get("llm_category") or None,
                llm_failed=bool(row.get("llm_failed", False)),
            ))

        inr_total = float(df[df["currency"] == "INR"]["amount"].sum())
        usd_total = float(df[df["currency"] == "USD"]["amount"].sum())
        top_merchants = df.groupby("merchant")["amount"].sum().nlargest(3).index.tolist()
        anomaly_count = int(df["is_anomaly"].sum())

        stats = {
            "total_spend_inr": inr_total,
            "total_spend_usd": usd_total,
            "top_merchants": top_merchants,
            "anomaly_count": anomaly_count,
            "category_breakdown": {
                k: float(v)
                for k, v in df.groupby("category")["amount"].sum().items()
            },
        }

        try:
            narrative = generate_narrative(stats)
            summary = JobSummary(
                job_id=job_id,
                total_spend_inr=narrative.get("total_spend_inr", inr_total),
                total_spend_usd=narrative.get("total_spend_usd", usd_total),
                top_merchants=narrative.get("top_merchants", top_merchants),
                anomaly_count=narrative.get("anomaly_count", anomaly_count),
                narrative=narrative.get("narrative", ""),
                risk_level=narrative.get("risk_level", "low"),
            )
        except Exception:
            logger.warning("LLM narrative failed for job %s, using fallback", job_id)
            summary = JobSummary(
                job_id=job_id,
                total_spend_inr=inr_total,
                total_spend_usd=usd_total,
                top_merchants=top_merchants,
                anomaly_count=anomaly_count,
                narrative="",
                risk_level="unknown",
            )

        db.add(summary)
        job.status = "completed"
        job.completed_at = datetime.utcnow()
        db.commit()

    except Exception as exc:
        logger.exception("Job %s failed", job_id)
        job.status = "failed"
        job.error_message = str(exc)
        db.commit()
        raise
    finally:
        db.close()
