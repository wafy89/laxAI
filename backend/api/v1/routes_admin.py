import hashlib
import os

from fastapi import APIRouter, BackgroundTasks, UploadFile, File, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.core.auth import get_current_admin_user
from backend.db.api.models import UserModel, UploadedFileModel
from backend.db.api.sqlite import get_db
from backend.services.embedding_service import existing_record_response, embed_in_background

router = APIRouter(prefix="/admin", tags=["admin"])

# Create uploads directory if it doesn't exist
UPLOAD_DIR = os.path.abspath("uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_file(
        file: UploadFile = File(...),
        current_user: UserModel = Depends(get_current_admin_user),
        db: Session = Depends(get_db),
        background_tasks: BackgroundTasks = None,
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
    if background_tasks:
        background_tasks.add_task(embed_in_background, file_record.id, file_record.file_path)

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


@router.get("/vector-store-info")
async def get_vector_store_info(
        current_user: UserModel = Depends(get_current_admin_user)
):
    """Debug endpoint: Show all documents in the vector store."""
    try:
        from ai_engine.db.vector_store import get_documents_store
        vector_store = get_documents_store()

        all_docs = vector_store.similarity_search("", k=100)
        all_docs = [doc for doc in all_docs if not doc.metadata.get("_init")]

        sources = {}
        for doc in all_docs:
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

        return {
            "total_chunks": len(all_docs),
            "sources": sources
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get vector store info: {str(e)}"
        )
