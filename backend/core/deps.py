"""Shared FastAPI dependencies."""
import os
from fastapi import Depends, HTTPException, status

from backend.core.auth import get_current_active_user
from backend.db.api.models import UserModel
from backend.services.rate_limiter import user_limiter, global_limiter


async def rate_limit(current_user: UserModel = Depends(get_current_active_user)):
    """Rate limiting dependency for chat endpoints."""
    if os.getenv("DISABLE_RATE_LIMIT"):
        return
    if not user_limiter.check(current_user.id):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="You've reached the free tier limit (20 messages/hour). Try again later.",
        )
    if not global_limiter.check("global"):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Service is busy. Try again in a few minutes.",
        )
