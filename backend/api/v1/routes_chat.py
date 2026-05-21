from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form, Request, BackgroundTasks

from ai_engine.services.agentic_ai_service import process_chat_agentic
from ai_engine.services.ai_service import process_chat, is_ai_configured
from ai_engine.services.chat_history_service import get_user_chat_history
from ai_engine.services.file_context_service import extract_and_validate_chat_file
from ai_engine.services.legal_info_extractor import update_summary_from_exchange
from backend.core.auth import get_current_active_user
from backend.db.api.models import UserModel
from backend.schemas.ai import AIRequest, AIResponse
from backend.schemas.chat import ChatHistory

router = APIRouter()


async def _extract_prompt_from_request(request: Request, prompt_form: str | None) -> str:
    prompt_text = ""
    content_type = request.headers.get("content-type", "")

    if "application/json" in content_type:
        try:
            body = await request.json()
            parsed = AIRequest(**body)
            prompt_text = parsed.prompt.strip()
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid JSON body.")
    else:
        prompt_text = (prompt_form or "").strip()

    if not prompt_text:
        raise HTTPException(status_code=400, detail="Prompt cannot be empty")
    if len(prompt_text) > 4000:
        raise HTTPException(status_code=400, detail="Prompt too long (max 4000 characters)")

    return prompt_text


@router.post("/", response_model=AIResponse)
async def chat_with_ai(
        request: Request,
        background_tasks: BackgroundTasks,
        prompt: str | None = Form(default=None),
        file: UploadFile | None = File(default=None),
        current_user: UserModel = Depends(get_current_active_user),
):
    """Chat endpoint with persistent user message history (JWT protected)"""

    if not is_ai_configured():
        raise HTTPException(status_code=500, detail="OpenAI API key not configured")

    prompt_text = await _extract_prompt_from_request(request, prompt)

    try:
        file_context = ""
        if file is not None:
            file_context = await extract_and_validate_chat_file(file)

        user_id = str(current_user.id)
        response_payload = await process_chat(
            user_id=user_id,
            prompt=prompt_text,
            file_context=file_context
        )
        background_tasks.add_task(
            update_summary_from_exchange,
            user_id=user_id,
            user_prompt=prompt_text,
            ai_response=response_payload["answer"],
        )
        return AIResponse(**response_payload)

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI processing error: {str(e)}")


@router.post("/agentic", response_model=AIResponse)
async def chat_with_ai_agentic(
        request: Request,
        background_tasks: BackgroundTasks,
        prompt: str | None = Form(default=None),
        file: UploadFile | None = File(default=None),
        current_user: UserModel = Depends(get_current_active_user),
):
    """Agentic chat endpoint with shared persistence (JWT protected)."""

    if not is_ai_configured():
        raise HTTPException(status_code=500, detail="OpenAI API key not configured")

    prompt_text = await _extract_prompt_from_request(request, prompt)

    try:
        file_context = ""
        if file is not None:
            file_context = await extract_and_validate_chat_file(file)

        user_id = str(current_user.id)
        response_payload = await process_chat_agentic(
            user_id=user_id,
            prompt=prompt_text,
            file_context=file_context
        )
        background_tasks.add_task(
            update_summary_from_exchange,
            user_id=user_id,
            user_prompt=prompt_text,
            ai_response=response_payload["answer"],
        )
        return AIResponse(**response_payload)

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
