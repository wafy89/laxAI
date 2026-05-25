from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form, Request, BackgroundTasks, Query

from ai_engine.services.agentic_ai_service import process_chat_agentic
from ai_engine.services.ai_service import process_chat, is_ai_configured
from ai_engine.services.chat_history_service import get_user_chat_history
from ai_engine.services.file_context_service import extract_and_validate_chat_file
from ai_engine.services.legal_info_extractor import update_summary_from_exchange
from ai_engine.services.session_service import (
    create_session,
    get_user_sessions,
    get_session,
    update_session_title,
    delete_session,
    ensure_default_session,
    auto_title_session,
)
from backend.core.auth import get_current_active_user
from backend.db.api.models import UserModel
from backend.schemas.ai import AIRequest, AIResponse
from backend.schemas.chat import (
    ChatHistory,
    ChatSessionResponse,
    CreateSessionRequest,
    UpdateSessionRequest,
)

router = APIRouter()


def _validate_session_access(session_id: str, user_id: str):
    """Ensure the session exists and belongs to the user."""
    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.user_id != user_id:
        raise HTTPException(status_code=403, detail="Access denied to this session")
    return session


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


# ── Session Management Endpoints ──────────────────────────────────────────


@router.get("/sessions", response_model=list[ChatSessionResponse])
async def list_sessions(
    current_user: UserModel = Depends(get_current_active_user),
):
    """List all chat sessions for the current user."""
    return get_user_sessions(str(current_user.id))


@router.post("/sessions", response_model=ChatSessionResponse)
async def create_chat_session(
    body: CreateSessionRequest,
    current_user: UserModel = Depends(get_current_active_user),
):
    """Create a new chat session."""
    title = body.title or "New Chat"
    return create_session(str(current_user.id), title)


@router.put("/sessions/{session_id}", response_model=ChatSessionResponse)
async def rename_chat_session(
    session_id: str,
    body: UpdateSessionRequest,
    current_user: UserModel = Depends(get_current_active_user),
):
    """Rename a chat session."""
    _validate_session_access(session_id, str(current_user.id))
    result = update_session_title(session_id, body.title)
    if not result:
        raise HTTPException(status_code=404, detail="Session not found")
    return result


@router.delete("/sessions/{session_id}")
async def remove_chat_session(
    session_id: str,
    current_user: UserModel = Depends(get_current_active_user),
):
    """Delete a chat session and its history."""
    _validate_session_access(session_id, str(current_user.id))
    ok = delete_session(session_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"message": "Session deleted"}


# ── Chat Endpoints ────────────────────────────────────────────────────────


@router.post("/", response_model=AIResponse)
async def chat_with_ai(
        request: Request,
        background_tasks: BackgroundTasks,
        prompt: str | None = Form(default=None),
        file: UploadFile | None = File(default=None),
        session_id: str | None = Form(default=None),
        current_user: UserModel = Depends(get_current_active_user),
):
    """Chat endpoint with per-session message history (JWT protected)."""

    if not is_ai_configured():
        raise HTTPException(status_code=500, detail="OpenAI API key not configured")

    prompt_text = await _extract_prompt_from_request(request, prompt)
    user_id = str(current_user.id)

    # Resolve session: use provided, or get/create default
    if session_id:
        _validate_session_access(session_id, user_id)
    else:
        session = ensure_default_session(user_id)
        session_id = session.id

    try:
        file_context = ""
        if file is not None:
            file_context = await extract_and_validate_chat_file(file)

        response_payload = await process_chat(
            user_id=user_id,
            session_id=session_id,
            prompt=prompt_text,
            file_context=file_context
        )

        background_tasks.add_task(
            update_summary_from_exchange,
            user_id=user_id,
            user_prompt=prompt_text,
            ai_response=response_payload["answer"],
        )

        background_tasks.add_task(
            auto_title_session,
            session_id,
            prompt_text,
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
        session_id: str | None = Form(default=None),
        current_user: UserModel = Depends(get_current_active_user),
):
    """Agentic chat endpoint with per-session persistence (JWT protected)."""

    if not is_ai_configured():
        raise HTTPException(status_code=500, detail="OpenAI API key not configured")

    prompt_text = await _extract_prompt_from_request(request, prompt)
    user_id = str(current_user.id)

    if session_id:
        _validate_session_access(session_id, user_id)
    else:
        session = ensure_default_session(user_id)
        session_id = session.id

    try:
        file_context = ""
        if file is not None:
            file_context = await extract_and_validate_chat_file(file)

        response_payload = await process_chat_agentic(
            user_id=user_id,
            session_id=session_id,
            prompt=prompt_text,
            file_context=file_context
        )

        background_tasks.add_task(
            update_summary_from_exchange,
            user_id=user_id,
            user_prompt=prompt_text,
            ai_response=response_payload["answer"],
        )

        background_tasks.add_task(
            auto_title_session,
            session_id,
            prompt_text,
        )

        return AIResponse(**response_payload)

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI processing error: {str(e)}")


@router.get("/history", response_model=ChatHistory)
async def get_chat_history(
        session_id: str = Query(..., description="Session ID to fetch history for"),
        current_user: UserModel = Depends(get_current_active_user),
):
    """Get chat history for a specific session (JWT protected)."""
    user_id = str(current_user.id)
    _validate_session_access(session_id, user_id)

    try:
        messages = get_user_chat_history(session_id, user_id)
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
