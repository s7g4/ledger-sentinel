import os
from datetime import UTC, datetime

import pandas as pd
import structlog

from app.core.config import settings
from app.db.database import SessionLocal
from app.db.models import Job, JobSummary, Transaction
from app.pipeline.anomaly import detect_anomalies
from app.pipeline.cleaner import clean_csv
from app.pipeline.llm import classify_batch, generate_narrative
from app.tasks.celery_app import celery_app

logger = structlog.get_logger()

# Tune this to stay within Gemini's context window per request.
# At ~50 tokens per transaction, 20 rows ~= 1k tokens — well within the 1M limit.
_CLASSIFY_BATCH_SIZE = 20


@celery_app.task(bind=True)
def process_csv_job(self, job_id: str, filepath: str):
    with SessionLocal() as db:
        try:
            job = db.query(Job).filter(Job.id == job_id).first()
            if not job:
                logger.error("job_not_found", job_id=job_id)
                return
            if job.status == "completed":
                # Guards against Celery redelivering this task (e.g. a worker
                # killed after the commit but before the broker ack): without
                # this, a redelivery would reprocess the file and insert a
                # second full set of Transaction rows for the same job.
                logger.warning("job_already_completed_skip_reprocess", job_id=job_id)
                return
            job.status = "processing"
            db.commit()

            logger.info(
                "job_started", job_id=job_id, filepath=filepath, demo_mode=settings.demo_mode
            )

            df = pd.read_csv(filepath, dtype=str)
            job.row_count_raw = len(df)

            df = clean_csv(df)
            df = detect_anomalies(df)
            job.row_count_clean = len(df)

            df["llm_category"] = None
            df["llm_failed"] = False

            uncategorised = df[df["category"] == "Uncategorised"]
            for i in range(0, len(uncategorised), _CLASSIFY_BATCH_SIZE):
                batch = uncategorised.iloc[i : i + _CLASSIFY_BATCH_SIZE]
                txns = batch[["txn_id", "merchant", "amount", "currency", "notes"]].to_dict(
                    "records"
                )
                try:
                    results = classify_batch(txns)
                    for txn_id, cat in results.items():
                        mask = df["txn_id"] == txn_id
                        df.loc[mask, "llm_category"] = cat
                        df.loc[mask, "category"] = cat
                except Exception:
                    logger.warning("llm_classification_failed", batch_offset=i, job_id=job_id)
                    df.loc[batch.index, "llm_failed"] = True

            # Use dict iteration instead of df.iterrows() for faster SQLAlchemy instantiation
            txns_data = df.to_dict(orient="records")
            db.add_all(
                [
                    Transaction(
                        job_id=job_id,
                        txn_id=row.get("txn_id"),
                        date=row.get("date") or "",
                        merchant=row.get("merchant") or "",
                        amount=float(row["amount"]) if row.get("amount") is not None else None,
                        currency=row.get("currency") or "",
                        status=row.get("status") or "",
                        category=row.get("category") or "Uncategorised",
                        account_id=row.get("account_id") or "",
                        is_anomaly=bool(row.get("is_anomaly", False)),
                        anomaly_reason=row.get("anomaly_reason") or None,
                        llm_category=row.get("llm_category") or None,
                        llm_failed=bool(row.get("llm_failed", False)),
                    )
                    for row in txns_data
                ]
            )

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
                    k: float(v) for k, v in df.groupby("category")["amount"].sum().items()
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
                logger.warning("llm_narrative_failed", job_id=job_id)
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
            job.completed_at = datetime.now(UTC)
            db.commit()
            logger.info("job_completed", job_id=job_id, clean_rows=job.row_count_clean)

        except Exception as exc:
            logger.exception("job_failed", job_id=job_id)
            db.rollback()
            try:
                # Re-fetch job on rolled back session to write failure status
                failed_job = db.query(Job).filter(Job.id == job_id).first()
                if failed_job:
                    failed_job.status = "failed"
                    failed_job.error_message = str(exc)
                    db.commit()
            except Exception as commit_exc:
                logger.exception("failed_to_mark_job_as_failed", job_id=job_id, exc=commit_exc)
            raise

        finally:
            # Uploaded CSVs are only needed for the duration of this task;
            # leaving them on disk indefinitely grows storage unbounded.
            if os.path.exists(filepath):
                os.remove(filepath)
