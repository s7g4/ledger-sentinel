import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.models import Base

engine = create_engine(
    os.environ["DATABASE_URL"],
    pool_pre_ping=True,  # drops stale connections before use
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
