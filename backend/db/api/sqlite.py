"""API database connection (users, authentication).

This database stores user accounts and authentication data.
Separate from AI database to allow different backup/retention policies.
"""
import os
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

SQLALCHEMY_DATABASE_URL = os.getenv("API_DATABASE_URL", "sqlite:///./api.db")

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False, "timeout": 30},
    isolation_level=None
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """Get API database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
