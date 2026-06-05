"""API database models (users, authentication)."""
import uuid
from datetime import datetime

from sqlalchemy import Column, String, Boolean, Integer, DateTime, ForeignKey

from backend.db.engine import Base


class UserModel(Base):
    """User account model."""
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    full_name = Column(String, nullable=True)
    is_active = Column(Boolean, default=True)
    role = Column(String, default="user", nullable=False)


class UploadedFileModel(Base):
    """Uploaded file metadata model."""
    __tablename__ = "uploaded_files"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    filename = Column(String, nullable=False)
    original_filename = Column(String, nullable=False)
    file_path = Column(String, nullable=False)
    size_bytes = Column(Integer, nullable=False)
    content_type = Column(String, nullable=True)
    uploaded_by = Column(String, ForeignKey("users.id"), nullable=False)
    uploaded_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    content_hash = Column(String, nullable=True, index=True)
    embedding_status = Column(String, nullable=False, default="pending")
    error_message = Column(String, nullable=True)
    chunks_count = Column(Integer, nullable=True)
