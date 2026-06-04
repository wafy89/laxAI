"""Shared database engine for PostgreSQL (Neon).

Both API and AI layers use the same PostgreSQL database.
Single public schema — table names are already unique across layers.
"""
import os

from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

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



