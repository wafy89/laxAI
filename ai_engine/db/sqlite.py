"""AI database connection (chat history, conversation summaries).

This database stores chat messages and AI-related data.
Can grow large and may have different retention policies than API database.
"""
import os
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

SQLALCHEMY_DATABASE_URL = os.getenv("AI_DATABASE_URL", "sqlite:///./ai.db")

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False, "timeout": 30},
    isolation_level=None
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_ai_db():
    """Get AI database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
