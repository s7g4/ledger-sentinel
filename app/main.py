from fastapi import FastAPI

from app.api.routes import router
from app.core.exceptions import AppException, app_exception_handler
from app.core.logging import setup_logging
from app.db.database import Base, engine

setup_logging()

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Transaction Processing Pipeline",
    description="AI-powered financial transaction processing with anomaly detection and LLM classification",
    version="1.0.0",
)

app.add_exception_handler(AppException, app_exception_handler)
app.include_router(router)
