import os

from fastapi import APIRouter, HTTPException, Depends

from backend.core.auth import get_current_active_user
from backend.db.api.models import UserModel
from backend.schemas.ai import AIRequest, AIResponse
from backend.schemas.chat import ChatHistory
from ai_engine.services.ai_service import process_chat, is_ai_configured
from ai_engine.services.chat_history_service import get_user_chat_history

router = APIRouter()


@router.post("/", response_model=AIResponse)
async def chat_with_ai(
        request: AIRequest,
        current_user: UserModel = Depends(get_current_active_user),
):
    """Chat endpoint with persistent user message history (JWT protected)"""

    if not is_ai_configured():
        raise HTTPException(status_code=500, detail="OpenAI API key not configured")

    # Validate input
    if not request.prompt or len(request.prompt.strip()) == 0:
        raise HTTPException(status_code=400, detail="Prompt cannot be empty")

    if len(request.prompt) > 4000:
        raise HTTPException(status_code=400, detail="Prompt too long (max 4000 characters)")

    try:
        user_id = str(current_user.id)
        response_text = await process_chat(user_id, request.prompt.strip())
        return AIResponse(response=response_text)

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI processing error: {str(e)}")


@router.get("/history", response_model=ChatHistory)
async def get_chat_history(
        current_user: UserModel = Depends(get_current_active_user),
):
    """Get user's complete chat history (JWT protected)"""

    try:
        user_id = str(current_user.id)
        messages = get_user_chat_history(user_id)
        return ChatHistory(messages=messages)

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error retrieving chat history: {str(e)}")


@router.get("/health")
async def ai_health():
    """Check if AI service is configured"""
    return {
        "status": "healthy" if is_ai_configured() else "misconfigured",
        "openai_api_key_configured": is_ai_configured()
    }
