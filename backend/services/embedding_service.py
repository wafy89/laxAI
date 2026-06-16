"""Embedding service: manages background embedding of uploaded files.

Runs embedding in a background thread (same process) to keep memory
under Render's 512 MB limit — avoids OOM from spawning a full subprocess.
"""
import os
import threading

from fastapi import status
from fastapi.responses import JSONResponse

from backend.db.api.models import UploadedFileModel
from backend.db.engine import SessionLocal
from backend.services.file_storage import download_file, is_r2_configured
from ai_engine.services.rag_service import load_and_embed_file


def run_embedding(file_id: str, file_path: str):
    """Run embedding in a background thread, updating DB status."""
    print(f"[EMBED] Starting embedding for file_id={file_id} path={file_path}")

    db = SessionLocal()
    try:
        record = db.query(UploadedFileModel).filter(UploadedFileModel.id == file_id).first()
        if record:
            record.embedding_status = "processing"
            db.commit()
    finally:
        db.close()

    temp_path = None
    try:
        if is_r2_configured():
            print(f"[EMBED] Downloading from R2: {file_path}")
            file_bytes = download_file(file_path)
            print(f"[EMBED] Downloaded {len(file_bytes)} bytes")
            filename = os.path.basename(file_path)
            temp_path = os.path.join("/tmp", f"{file_id}_{filename}")
            with open(temp_path, "wb") as f:
                f.write(file_bytes)
            actual_path = temp_path
        else:
            actual_path = file_path

        print(f"[EMBED] Calling load_and_embed_file for {actual_path}")
        result = load_and_embed_file(actual_path, file_id)
        print(f"[EMBED] load_and_embed_file returned: {result}")
    except Exception as e:
        print(f"[EMBED] Exception: {e}")
        import traceback
        traceback.print_exc()
        result = {"error": str(e)}
    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)
            print(f"[EMBED] Cleaned up temp file")

    db = SessionLocal()
    try:
        record = db.query(UploadedFileModel).filter(UploadedFileModel.id == file_id).first()
        if record:
            if "error" in result:
                record.embedding_status = "error"
                record.error_message = result["error"]
                print(f"[EMBED] Set status to error: {result['error']}")
            else:
                record.embedding_status = "done"
                record.chunks_count = result.get("chunks_added", 0)
                print(f"[EMBED] Set status to done, chunks={record.chunks_count}")
            db.commit()
    finally:
        db.close()


def embed_in_background(file_id: str, file_path: str):
    """Run embedding in a background thread."""
    t = threading.Thread(target=run_embedding, args=(file_id, file_path), daemon=True)
    t.start()


def existing_record_response(existing: UploadedFileModel):
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": "A file with identical content was already uploaded.",
            "existing_file_id": existing.id,
            "existing_filename": existing.original_filename,
            "existing_status": existing.embedding_status,
            "uploaded_at": existing.uploaded_at.isoformat(),
        }
    )


def delete_vector_embeddings(file_id: str) -> int:
    """Remove all vector embeddings for a given file_id from pgvector.
    Returns the number of chunks removed."""
    from ai_engine.db.vector_store import delete_documents_by_file_id
    return delete_documents_by_file_id(file_id)
