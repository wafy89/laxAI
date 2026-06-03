"""User fact management endpoints — view, edit, delete facts and per-session exclusions."""
from fastapi import APIRouter, Depends, HTTPException

from ai_engine.services.fact_service import (
    get_facts,
    upsert_fact,
    update_fact,
    delete_fact,
    get_session_exclusions,
    set_session_exclusions,
    resolve_session_summary,
    get_session_facts,
    delete_session_facts,
)
from ai_engine.services.session_service import get_session
from backend.core.auth import get_current_active_user
from backend.db.api.models import UserModel
from backend.schemas.chat import FactResponse, FactUpdateRequest, SessionExclusionsRequest

router = APIRouter(tags=["Facts"])


def _validate_session_access(session_id: str, user_id: str):
    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.user_id != user_id:
        raise HTTPException(status_code=403, detail="Access denied to this session")
    return session


@router.get("/facts", response_model=list[FactResponse])
async def list_facts(
    current_user: UserModel = Depends(get_current_active_user),
):
    """Get all saved facts about the current user."""
    return get_facts(str(current_user.id))


@router.put("/facts", response_model=FactResponse)
async def create_or_update_fact(
    body: FactUpdateRequest,
    current_user: UserModel = Depends(get_current_active_user),
):
    """Create or update a fact by label. If label exists, overwrites it."""
    return upsert_fact(str(current_user.id), body.category, body.label, body.content)


@router.put("/facts/{fact_id}", response_model=FactResponse)
async def edit_fact(
    fact_id: str,
    body: FactUpdateRequest,
    current_user: UserModel = Depends(get_current_active_user),
):
    """Edit a specific fact by ID."""
    result = update_fact(fact_id, str(current_user.id), category=body.category, content=body.content)
    if not result:
        raise HTTPException(status_code=404, detail="Fact not found")
    return result


@router.delete("/facts/{fact_id}")
async def remove_fact(
    fact_id: str,
    current_user: UserModel = Depends(get_current_active_user),
):
    """Delete a fact permanently. Also removes it from all session exclusions."""
    ok = delete_fact(fact_id, str(current_user.id))
    if not ok:
        raise HTTPException(status_code=404, detail="Fact not found")
    return {"message": "Fact deleted"}


@router.get("/sessions/{session_id}/exclusions", response_model=list[str])
async def list_session_exclusions(
    session_id: str,
    current_user: UserModel = Depends(get_current_active_user),
):
    """Get list of fact IDs excluded from this session's context."""
    user_id = str(current_user.id)
    _validate_session_access(session_id, user_id)
    return get_session_exclusions(session_id, user_id)


@router.put("/sessions/{session_id}/exclusions", response_model=list[str])
async def update_session_exclusions(
    session_id: str,
    body: SessionExclusionsRequest,
    current_user: UserModel = Depends(get_current_active_user),
):
    """Replace all excluded fact IDs for a session."""
    user_id = str(current_user.id)
    _validate_session_access(session_id, user_id)
    return set_session_exclusions(session_id, user_id, body.fact_ids)


@router.get("/sessions/{session_id}/session-facts", response_model=list[FactResponse])
async def list_session_facts(
    session_id: str,
    current_user: UserModel = Depends(get_current_active_user),
):
    """Get facts that were extracted within this specific session (tagged with session_id)."""
    user_id = str(current_user.id)
    _validate_session_access(session_id, user_id)
    return get_session_facts(session_id, user_id)


@router.delete("/sessions/{session_id}/session-facts")
async def remove_session_facts(
    session_id: str,
    current_user: UserModel = Depends(get_current_active_user),
):
    """Delete all facts extracted within this specific session."""
    user_id = str(current_user.id)
    _validate_session_access(session_id, user_id)
    count = delete_session_facts(session_id, user_id)
    return {"message": f"Deleted {count} fact(s) from session", "deleted": count}


@router.get("/sessions/{session_id}/resolved-summary")
async def get_resolved_summary(
    session_id: str,
    current_user: UserModel = Depends(get_current_active_user),
):
    """Preview what summary would be sent to the LLM in this session (after exclusions)."""
    user_id = str(current_user.id)
    _validate_session_access(session_id, user_id)
    summary = resolve_session_summary(user_id, session_id)
    return {"summary": summary}
