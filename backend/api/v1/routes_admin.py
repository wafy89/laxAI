import hashlib
import os
from datetime import datetime

from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import Any

from backend.core.auth import get_current_admin_user
from backend.db.api.models import UserModel, UploadedFileModel
from backend.db.engine import get_db
from backend.services.embedding_service import existing_record_response, embed_in_background, delete_vector_embeddings
from backend.services.file_storage import upload_file, delete_file as storage_delete_file, file_exists, StorageError

router = APIRouter(tags=["admin"])


class ModelUpdateRequest(BaseModel):
    chat_model: str | None = None
    extractor_model: str | None = None


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def admin_upload_file(
        file: UploadFile = File(...),
        current_user: UserModel = Depends(get_current_admin_user),
        db: Session = Depends(get_db),
):
    """
    Upload a file (admin only).
    Saves file, creates DB record with embedding_status=pending,
    then embeds in background.
    """
    max_size = 100 * 1024 * 1024  # 100MB

    raw = await file.read()
    file_size = len(raw)

    if file_size > max_size:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File too large. Maximum size is {max_size}MB."
        )

    content_hash = hashlib.sha256(raw).hexdigest()

    existing = db.query(UploadedFileModel).filter(
        UploadedFileModel.content_hash == content_hash
    ).first()
    if existing:
        # If the physical file is gone (e.g. container restart wiped local storage),
        # remove the stale record and allow a fresh upload.
        try:
            if not file_exists(existing.file_path):
                delete_vector_embeddings(existing.id)
                db.delete(existing)
                db.commit()
            else:
                return existing_record_response(existing)
        except StorageError:
            return existing_record_response(existing)

    # Save the file via storage service (R2 or local fallback)
    try:
        storage_path = upload_file(content_hash, file.filename, raw)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save file: {str(e)}"
        )

    # Persist metadata with status=pending
    file_record = UploadedFileModel(
        filename=file.filename,
        original_filename=file.filename,
        file_path=str(storage_path),
        size_bytes=file_size,
        content_type=file.content_type,
        uploaded_by=current_user.id,
        content_hash=content_hash,
        embedding_status="pending",
    )
    db.add(file_record)
    db.commit()
    db.refresh(file_record)

    # Kick off background embedding
    embed_in_background(file_record.id, file_record.file_path)

    return {
        "message": "File uploaded successfully. Embedding in progress.",
        "file_id": file_record.id,
        "filename": file.filename,
        "original_filename": file.filename,
        "size_bytes": file_size,
        "path": str(storage_path),
        "uploaded_by": current_user.email,
        "uploaded_at": file_record.uploaded_at.isoformat(),
        "embedding_status": "pending",
    }


@router.get("/files")
async def list_files(
        current_user: UserModel = Depends(get_current_admin_user),
        db: Session = Depends(get_db)
):
    """List all uploaded files with embedding status."""
    files = db.query(UploadedFileModel).order_by(UploadedFileModel.uploaded_at.desc()).all()
    return [
        {
            "id": f.id,
            "filename": f.filename,
            "original_filename": f.original_filename,
            "size_bytes": f.size_bytes,
            "content_type": f.content_type,
            "uploaded_by": f.uploaded_by,
            "uploaded_at": f.uploaded_at.isoformat(),
            "embedding_status": f.embedding_status,
            "error_message": f.error_message,
        }
        for f in files
    ]


@router.delete("/files/{file_id}")
async def delete_file(
        file_id: str,
        current_user: UserModel = Depends(get_current_admin_user),
        db: Session = Depends(get_db),
):
    """Delete a file record and its physical file. Also removes FAISS embeddings."""
    record = db.query(UploadedFileModel).filter(UploadedFileModel.id == file_id).first()
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")

    # Remove from FAISS
    removed = 0
    try:
        removed = delete_vector_embeddings(file_id)
    except Exception as e:
        pass

    # Delete physical file
    try:
        storage_delete_file(record.file_path)
    except StorageError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))

    # Delete DB record
    db.delete(record)
    db.commit()

    return {
        "message": "File deleted",
        "file_id": file_id,
        "chunks_removed": removed,
    }


@router.post("/files/{file_id}/reembed")
async def reembed_file(
        file_id: str,
        current_user: UserModel = Depends(get_current_admin_user),
        db: Session = Depends(get_db),
):
    """Re-embed a file that failed. Only allowed when embedding_status is 'error'."""
    record = db.query(UploadedFileModel).filter(UploadedFileModel.id == file_id).first()
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")

    if record.embedding_status != "error":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Re-embed is only allowed for files with failed embeddings",
        )

    try:
        if not file_exists(record.file_path):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Physical file not found in storage")
    except StorageError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))

    # Delete existing embeddings
    try:
        delete_vector_embeddings(file_id)
    except Exception as e:
        pass

    # Reset status
    record.embedding_status = "pending"
    record.error_message = None
    db.commit()

    # Kick off background embedding
    embed_in_background(file_id, record.file_path)

    return {
        "message": "Re-embedding started",
        "file_id": file_id,
        "embedding_status": "pending",
    }


@router.get("/vector-store-info")
async def get_vector_store_info(
        current_user: UserModel = Depends(get_current_admin_user)
):
    """Show vector store contents using raw SQL query.
    Falls back gracefully when using SQLite (pre-migration)."""
    try:
        from sqlalchemy import text
        from backend.db.engine import SessionLocal, DATABASE_URL

        is_sqlite = DATABASE_URL.startswith("sqlite")

        with SessionLocal() as db:
            if is_sqlite:
                from backend.db.api.models import UploadedFileModel
                done_files = db.query(UploadedFileModel).filter(
                    UploadedFileModel.embedding_status == "done"
                ).all()
                sources = {}
                total_chunks = 0
                for f in done_files:
                    chunk_count = f.chunks_count or 1
                    sources[f.original_filename or f.filename] = {
                        "chunks": chunk_count,
                        "total_chars": f.size_bytes or 0,
                        "legal_units": [],
                    }
                    total_chunks += chunk_count
                return {
                    "total_chunks": total_chunks,
                    "sources": sources,
                    "note": "SQLite mode — chunks from latest embedding run. PGVector not available."
                }

            result = db.execute(
                text("""
                    SELECT
                        cmetadata->>'source' AS source,
                        COUNT(*) AS chunks,
                        SUM(LENGTH(document)) AS total_chars
                    FROM langchain_pg_embedding
                    WHERE cmetadata->>'source' IS NOT NULL
                    GROUP BY cmetadata->>'source'
                    ORDER BY chunks DESC
                """)
            )
            rows = result.fetchall()

        sources = {}
        total_chunks = 0
        for row in rows:
            source, chunks, total_chars = row
            total_chunks += chunks
            sources[source] = {
                "chunks": chunks,
                "total_chars": total_chars,
                "legal_units": [],
            }

        return {
            "total_chunks": total_chunks,
            "sources": sources
        }
    except Exception as e:
        return {"total_chunks": 0, "sources": {}, "note": f"Could not read vector store: {str(e)}"}


@router.post("/backfill-facts")
async def backfill_facts(
        current_user: UserModel = Depends(get_current_admin_user),
):
    """One-time backfill: extract structured facts from existing text summaries."""
    from ai_engine.services.fact_service import backfill_all_users
    results = backfill_all_users()
    return {
        "message": f"Backfilled facts for {len(results)} users",
        "details": results,
    }


@router.get("/cost-summary")
async def get_cost_summary(
        year: int | None = Query(default=None),
        month: int | None = Query(default=None),
        current_user: UserModel = Depends(get_current_admin_user),
):
    """Get token cost summary. Optional year/month filter for monthly view."""
    from ai_engine.services.cost_tracker import get_cost_summary_full

    return get_cost_summary_full(year, month)


@router.get("/models")
async def get_models(
        current_user: UserModel = Depends(get_current_admin_user),
):
    """Get currently active model names."""
    from ai_engine.services.llm_factory import get_active_models
    return get_active_models()


@router.put("/models")
async def update_models(
        body: ModelUpdateRequest,
        current_user: UserModel = Depends(get_current_admin_user),
):
    """Update model names and reload LLMs."""
    from ai_engine.services.llm_factory import set_active_model, get_active_models

    if body.chat_model:
        set_active_model("chat", body.chat_model)
    if body.extractor_model:
        set_active_model("extractor", body.extractor_model)

    return get_active_models()


# ── Prompt Configuration ─────────────────────────────────────────────────


@router.get("/prompts")
async def get_prompts(
    current_user: UserModel = Depends(get_current_admin_user),
):
    """List all configurable prompts with current values and defaults."""
    from ai_engine.services.prompt_service import get_all_prompts
    return get_all_prompts()


class PromptUpdateRequest(BaseModel):
    key: str
    value: str


@router.put("/prompts")
async def update_prompt(
    body: PromptUpdateRequest,
    current_user: UserModel = Depends(get_current_admin_user),
):
    """Update a prompt value, saving the old value as a version."""
    from ai_engine.services.prompt_service import set_prompt
    return set_prompt(body.key, body.value)


@router.get("/prompts/{key}/versions")
async def get_prompt_versions(
    key: str,
    current_user: UserModel = Depends(get_current_admin_user),
):
    """Get version history for a specific prompt."""
    from ai_engine.services.prompt_service import get_prompt_versions
    return get_prompt_versions(key)


@router.post("/prompts/{key}/restore/{version_id}")
async def restore_prompt_version(
    key: str,
    version_id: str,
    current_user: UserModel = Depends(get_current_admin_user),
):
    """Restore a prompt to a previous version."""
    from ai_engine.services.prompt_service import restore_prompt_version
    try:
        return restore_prompt_version(key, version_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.delete("/prompts/{key}")
async def reset_prompt(
    key: str,
    current_user: UserModel = Depends(get_current_admin_user),
):
    """Reset a prompt to its default value."""
    from ai_engine.services.prompt_service import reset_prompt
    try:
        return reset_prompt(key)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
