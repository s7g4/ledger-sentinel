from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes import router
from app.core.exceptions import AppException, app_exception_handler
from app.core.logging import setup_logging

setup_logging()


@asynccontextmanager
async def lifespan(application: FastAPI):
    # Startup: nothing to do here — Alembic handles migrations via `alembic upgrade head`
    # in the Docker entrypoint. We intentionally do NOT call create_all() to keep
    # Alembic as the single source of truth for schema state.
    yield
    # Shutdown: connection pool is disposed automatically by SQLAlchemy


app = FastAPI(
    title="Transaction Processing Pipeline",
    description="AI-powered financial transaction processing with anomaly detection and LLM classification",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_exception_handler(AppException, app_exception_handler)
app.include_router(router)
