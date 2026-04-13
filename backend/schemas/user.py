from pydantic import BaseModel, EmailStr
from typing import Optional, Literal


class UserBase(BaseModel):
    email: EmailStr
    full_name: Optional[str] = None


class UserCreate(UserBase):
    password: str


class User(UserBase):
    id: str
    is_active: bool
    role: Literal["user", "admin"]

    class Config:
        from_attributes = True
