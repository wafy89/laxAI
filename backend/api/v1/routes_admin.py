import hashlib
import os
from datetime import datetime

from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.core.auth import get_current_admin_user
from backend.db.api.models import UserModel, UploadedFileModel
from backend.db.api.sqlite import get_db
from backend.services.embedding_service import existing_record_response, embed_in_background, delete_vector_embeddings

router = APIRouter(tags=["admin"])


class ModelUpdateRequest(BaseModel):
    chat_model: str | None = None
    extractor_model: str | None = None

# Create uploads directory if it doesn't exist
UPLOAD_DIR = os.path.abspath("uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_file(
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
        return existing_record_response(existing)

    # Safe filename (cross-platform)
    safe_filename = os.path.basename(file.filename.replace(" ", "_"))
    file_path = os.path.join(UPLOAD_DIR, safe_filename)

    counter = 1
    filename, file_ext = os.path.splitext(safe_filename)
    while os.path.exists(file_path):
        safe_filename = f"{filename}_{counter}{file_ext}"
        file_path = os.path.join(UPLOAD_DIR, safe_filename)
        counter += 1

    # Save the file
    try:
        with open(file_path, "wb") as f:
            f.write(raw)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save file: {str(e)}"
        )

    # Persist metadata with status=pending
    file_record = UploadedFileModel(
        filename=safe_filename,
        original_filename=file.filename,
        file_path=str(file_path),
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
        "filename": safe_filename,
        "original_filename": file.filename,
        "size_bytes": file_size,
        "path": str(file_path),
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
    if os.path.exists(record.file_path):
        try:
            os.remove(record.file_path)
        except Exception as e:
            pass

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
    """Re-embed a file that is stuck in pending or error status."""
    record = db.query(UploadedFileModel).filter(UploadedFileModel.id == file_id).first()
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")

    if not os.path.exists(record.file_path):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Physical file not found on disk")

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
    """Show vector store contents using FAISS index ntotal and docstore direct access."""
    try:
        from ai_engine.db.vector_store import get_documents_store
        vector_store = get_documents_store()

        docstore_dict = getattr(vector_store.docstore, "_dict", {})

        sources = {}
        for doc_id, doc in docstore_dict.items():
            if doc.metadata.get("_init"):
                continue
            source = doc.metadata.get('source', 'Unknown')
            if source not in sources:
                sources[source] = {
                    "chunks": 0,
                    "legal_units": [],
                    "total_chars": 0
                }
            sources[source]["chunks"] += 1
            sources[source]["total_chars"] += len(doc.page_content)
            if doc.metadata.get('legal_unit'):
                unit = f"{doc.metadata.get('legal_unit')} {doc.metadata.get('unit_number', '')}"
                if unit not in sources[source]["legal_units"]:
                    sources[source]["legal_units"].append(unit)

        total_chunks = sum(s["chunks"] for s in sources.values())

        return {
            "total_chunks": total_chunks,
            "sources": sources
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get vector store info: {str(e)}"
        )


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
    from ai_engine.services.cost_tracker import get_cost_summary, get_monthly_cost

    now = datetime.utcnow()
    y = year or now.year
    m = month or now.month

    monthly = get_monthly_cost(y, m)
    summary = get_cost_summary()

    return {
        **summary,
        "this_month": monthly,
    }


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
