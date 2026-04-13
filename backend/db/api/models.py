"""API database models (users, authentication)."""
import uuid

from sqlalchemy import Column, String, Boolean

from backend.db.api.sqlite import Base


class UserModel(Base):
    """User account model."""
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    full_name = Column(String, nullable=True)
    is_active = Column(Boolean, default=True)
    role = Column(String, default="user", nullable=False)
