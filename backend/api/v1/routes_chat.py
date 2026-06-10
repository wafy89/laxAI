from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form, Request, BackgroundTasks, Query
from groq import (
    APIConnectionError,
    APIStatusError,
    RateLimitError,
    AuthenticationError,
)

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
    touch_session,
    set_session_privacy,
    clear_session_messages,
)
from backend.core.auth import get_current_active_user
from backend.core.deps import rate_limit
from backend.db.api.models import UserModel
from backend.schemas.ai import AIRequest, AIResponse
from backend.schemas.chat import (
    ChatHistory,
    ChatMessage,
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


@router.delete("/sessions/{session_id}/messages")
async def clear_session_messages_endpoint(
    session_id: str,
    current_user: UserModel = Depends(get_current_active_user),
):
    """Clear all chat messages for a session without deleting the session."""
    _validate_session_access(session_id, str(current_user.id))
    clear_session_messages(session_id)
    return {"message": "Chat history cleared"}


@router.put("/sessions/{session_id}/privacy")
async def toggle_session_privacy(
    session_id: str,
    body: dict,
    current_user: UserModel = Depends(get_current_active_user),
):
    """Toggle private mode for a session. When private, summary is excluded
    and chat history auto-deletes after 1 hour."""
    user_id = str(current_user.id)
    _validate_session_access(session_id, user_id)
    is_private = body.get("is_private", False)
    result = set_session_privacy(session_id, user_id, is_private)
    if not result:
        raise HTTPException(status_code=404, detail="Session not found")
    return ChatSessionResponse(
        id=result.id,
        title=result.title,
        created_at=result.created_at,
        updated_at=result.updated_at,
        is_private=result.is_private,
    )


# ── Chat Endpoints ────────────────────────────────────────────────────────


async def _resolve_session(session_id: str | None, user_id: str) -> str:
    """Validate or create a session, return the session_id."""
    if session_id:
        _validate_session_access(session_id, user_id)
        return session_id
    session = ensure_default_session(user_id)
    return session.id


async def _handle_chat_request(
    request: Request,
    background_tasks: BackgroundTasks,
    prompt: str | None,
    file: UploadFile | None,
    session_id: str | None,
    current_user: UserModel,
    chat_mode: str,
) -> AIResponse:
    """Common chat handler for both legacy and agentic modes."""
    if not is_ai_configured():
        raise HTTPException(status_code=500, detail="AI service API key not configured. Set GROQ_API_KEY in .env.")

    prompt_text = await _extract_prompt_from_request(request, prompt)
    user_id = str(current_user.id)
    resolved_session_id = await _resolve_session(session_id, user_id)

    try:
        file_context = ""
        if file is not None:
            file_context = await extract_and_validate_chat_file(file)

        session = get_session(resolved_session_id)
        is_private = session.is_private if session else False

        process_fn = process_chat_agentic if chat_mode == "agentic" else process_chat
        response_payload = await process_fn(
            user_id=user_id,
            session_id=resolved_session_id,
            prompt=prompt_text,
            file_context=file_context,
            is_private=is_private,
        )

        touch_session(resolved_session_id)

        background_tasks.add_task(
            update_summary_from_exchange,
            user_id=user_id,
            user_prompt=prompt_text,
            ai_response=response_payload["answer"],
            session_id=resolved_session_id,
            skip_text_summary=is_private,
        )

        background_tasks.add_task(
            auto_title_session,
            resolved_session_id,
            prompt_text,
        )
        return AIResponse(**response_payload)

    except APIConnectionError:
        raise HTTPException(status_code=503, detail="AI service is currently unreachable. Please try again later.")
    except APIStatusError as e:
        raise HTTPException(status_code=502, detail=f"AI service returned an error (status {e.status_code}). Please try again later.")
    except RateLimitError:
        raise HTTPException(status_code=429, detail="Too many requests to the AI service. Please wait a moment and try again.")
    except AuthenticationError:
        raise HTTPException(status_code=500, detail="AI service is misconfigured. Please contact the administrator.")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI processing error: {str(e)}")


@router.post("/", response_model=AIResponse)
async def chat_with_ai(
        request: Request,
        background_tasks: BackgroundTasks,
        prompt: str | None = Form(default=None),
        file: UploadFile | None = File(default=None),
        session_id: str | None = Form(default=None),
        current_user: UserModel = Depends(get_current_active_user),
        _=Depends(rate_limit),
):
    """Legacy chat endpoint with per-session message history (JWT protected)."""
    return await _handle_chat_request(request, background_tasks, prompt, file, session_id, current_user, "legacy")


# @router.post("/agentic", response_model=AIResponse)
# async def chat_with_ai_agentic(
#         request: Request,
#         background_tasks: BackgroundTasks,
#         prompt: str | None = Form(default=None),
#         file: UploadFile | None = File(default=None),
#         session_id: str | None = Form(default=None),
#         current_user: UserModel = Depends(get_current_active_user),
#         _=Depends(rate_limit),
# ):
#     """Agentic chat endpoint with per-session persistence (JWT protected)."""
#     return await _handle_chat_request(request, background_tasks, prompt, file, session_id, current_user, "agentic")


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
        return ChatHistory(messages=[ChatMessage(**m) for m in messages])

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error retrieving chat history: {str(e)}")


@router.get("/health")
async def ai_health():
    """Check if AI service is configured"""
    return {
        "status": "healthy" if is_ai_configured() else "misconfigured",
        "ai_configured": is_ai_configured()
    }
