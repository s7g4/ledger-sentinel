from pydantic import BaseModel


class JobUploadResponse(BaseModel):
    job_id: str
    status: str = "pending"


class SummaryBrief(BaseModel):
    anomaly_count: int | None = None
    risk_level: str | None = None
    narrative: str | None = None


class JobStatusResponse(BaseModel):
    job_id: str
    status: str
    summary: SummaryBrief | None = None


class TransactionOut(BaseModel):
    txn_id: str | None
    date: str | None
    merchant: str | None
    amount: float | None
    currency: str | None
    status: str | None
    category: str | None
    account_id: str | None
    is_anomaly: bool
    anomaly_reason: str | None
    llm_category: str | None
    llm_failed: bool


class SummaryFull(BaseModel):
    total_spend_inr: float | None
    total_spend_usd: float | None
    top_merchants: list | None
    anomaly_count: int | None
    narrative: str | None
    risk_level: str | None


class JobResultsResponse(BaseModel):
    transactions: list[TransactionOut]
    anomalies: list[TransactionOut]
    category_breakdown: dict[str, float]
    summary: SummaryFull | None


class JobListItem(BaseModel):
    job_id: str
    filename: str
    status: str
    row_count: int | None
    created_at: str | None


class HealthResponse(BaseModel):
    status: str
    db: bool
    redis: bool
    worker: bool
