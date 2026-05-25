import hashlib
import os

from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from backend.core.auth import get_current_admin_user
from backend.db.api.models import UserModel, UploadedFileModel
from backend.db.api.sqlite import get_db

router = APIRouter(prefix="/admin", tags=["admin"])

# Create uploads directory if it doesn't exist
UPLOAD_DIR = os.path.abspath("uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_file(
        file: UploadFile = File(...),
        current_user: UserModel = Depends(get_current_admin_user),
        db: Session = Depends(get_db)
):
    """
    Upload a file (admin only).
    Checks for duplicate content via SHA-256 before saving or embedding.
    """
    max_size = 300 * 1024 * 1024  # 300MB

    # Read file content into memory for hashing
    raw = await file.read()
    file_size = len(raw)

    if file_size > max_size:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File too large. Maximum size is {max_size}MB."
        )

    content_hash = hashlib.sha256(raw).hexdigest()

    # Duplicate check — same content already uploaded?
    existing = db.query(UploadedFileModel).filter(
        UploadedFileModel.content_hash == content_hash
    ).first()
    if existing:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={
                "detail": "A file with identical content was already uploaded.",
                "existing_file_id": existing.id,
                "existing_filename": existing.original_filename,
                "uploaded_at": existing.uploaded_at.isoformat(),
            }
        )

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

    # Persist metadata (including hash)
    file_record = UploadedFileModel(
        filename=safe_filename,
        original_filename=file.filename,
        file_path=str(file_path),
        size_bytes=file_size,
        content_type=file.content_type,
        uploaded_by=current_user.id,
        content_hash=content_hash,
    )
    db.add(file_record)
    db.commit()
    db.refresh(file_record)

    # Auto-embed into RAG (only for new content)
    embedding_result = {"embedded": False, "chunks": 0, "error": None}
    try:
        from ai_engine.services.rag_service import load_and_embed_file
        result = load_and_embed_file(file_record.file_path, file_record.id)
        if "error" in result:
            embedding_result["error"] = result["error"]
        else:
            embedding_result["embedded"] = True
            embedding_result["chunks"] = result.get("chunks_added", 0)
    except Exception as e:
        embedding_result["error"] = str(e)

    return {
        "message": "File uploaded and embedded successfully" if embedding_result[
            "embedded"] else "File uploaded but embedding failed",
        "file_id": file_record.id,
        "filename": safe_filename,
        "original_filename": file.filename,
        "size_bytes": file_size,
        "path": str(file_path),
        "uploaded_by": current_user.email,
        "uploaded_at": file_record.uploaded_at.isoformat(),
        "embedding": embedding_result
    }


@router.get("/vector-store-info")
async def get_vector_store_info(
        current_user: UserModel = Depends(get_current_admin_user)
):
    """
    Debug endpoint: Show all documents in the vector store.
    Admin only.
    """
    try:
        from ai_engine.db.vector_store import get_documents_store
        vector_store = get_documents_store()

        # Get all documents (with empty query to get everything)
        all_docs = vector_store.similarity_search("", k=100)

        # Filter out dummy init documents
        all_docs = [doc for doc in all_docs if not doc.metadata.get("_init")]

        # Group by source file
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
