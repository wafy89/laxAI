"""Shared database engine for PostgreSQL (Neon).

Both API and AI layers use the same PostgreSQL database.
Single public schema — table names are already unique across layers.
"""
import os
import time
import functools

from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import OperationalError

DATABASE_URL = os.getenv("NEON_DATABASE_URL", "sqlite:///./dev.db")

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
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


def retry_on_lock(max_retries=3, delay=0.5):
    """Retry database operations on SQLite lock with exponential backoff.
    TODO: Remove when fully migrated to PostgreSQL."""
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except OperationalError as e:
                    if "database is locked" in str(e) and attempt < max_retries - 1:
                        time.sleep(delay * (2 ** attempt))
                    else:
                        raise
        return wrapper
    return decorator
