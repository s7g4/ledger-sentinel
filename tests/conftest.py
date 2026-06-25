import os
from unittest.mock import MagicMock

import pytest

# Set test environment variables
os.environ["DATABASE_URL"] = "sqlite:///./test.db"
os.environ["REDIS_URL"] = "redis://localhost:6379/0"
os.environ["GEMINI_API_KEY"] = "test-key"

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Ensure we use test db session in routes
# We don't override dependency since SessionLocal is imported and called directly in routes.py
# But we can override engine/SessionLocal in app.db.database directly.
import app.db.database as db_module
from app.db.database import Base
from app.main import app

engine = create_engine("sqlite:///./test.db", connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Monkeypatch db SessionLocal for tests
db_module.engine = engine
db_module.SessionLocal = TestingSessionLocal


@pytest.fixture(scope="session", autouse=True)
def init_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
    if os.path.exists("./test.db"):
        os.remove("./test.db")


@pytest.fixture
def db_session():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture(autouse=True)
def mock_celery_delay(monkeypatch):
    mock_delay = MagicMock()
    monkeypatch.setattr("app.tasks.worker.process_csv_job.delay", mock_delay)
    return mock_delay
