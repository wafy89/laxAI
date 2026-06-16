"""Embedding service: manages background embedding of uploaded files.

Runs embedding in a background thread (same process) to keep memory
under Render's 512 MB limit — avoids OOM from spawning a full subprocess.
"""
import os
import sys
import threading
import traceback

from fastapi import status
from fastapi.responses import JSONResponse

from backend.db.api.models import UploadedFileModel
from backend.db.engine import SessionLocal
from backend.services.file_storage import download_file, is_r2_configured
from ai_engine.services.rag_service import load_and_embed_file


def embed_file(file_id: str, file_path: str) -> dict:
    """Core embedding logic extracted so run_embedding can wrap it safely."""
    if is_r2_configured():
        print("[EMBED] Downloading from R2", flush=True)
        file_bytes = download_file(file_path)
        print(f"[EMBED] Downloaded {len(file_bytes)} bytes", flush=True)
        filename = os.path.basename(file_path)
        temp_path = os.path.join("/tmp", f"{file_id}_{filename}")
        with open(temp_path, "wb") as f:
            f.write(file_bytes)
        actual_path = temp_path
    else:
        temp_path = None
        actual_path = file_path

    print(f"[EMBED] Calling load_and_embed_file for {actual_path}", flush=True)
    result = load_and_embed_file(actual_path, file_id)
    print(f"[EMBED] Result: {result}", flush=True)

    if temp_path and os.path.exists(temp_path):
        os.remove(temp_path)
        print("[EMBED] Cleaned up temp file", flush=True)

    return result


def run_embedding(file_id: str, file_path: str):
    """Run embedding in a background thread, updating DB status."""
    e_log(f"Starting embedding for file_id={file_id} path={file_path}")

    try:
        db = SessionLocal()
        try:
            record = db.query(UploadedFileModel).filter(UploadedFileModel.id == file_id).first()
            if record:
                record.embedding_status = "processing"
                db.commit()
                e_log("Set DB status to processing")
        finally:
            db.close()
    except Exception as e:
        e_log(f"DB status update failed: {e}")
        e_log(traceback.format_exc())
        return

    try:
        result = embed_file(file_id, file_path)
    except Exception as e:
        e_log(f"embed_file raised: {e}")
        e_log(traceback.format_exc())
        result = {"error": str(e)}

    try:
        db = SessionLocal()
        try:
            record = db.query(UploadedFileModel).filter(UploadedFileModel.id == file_id).first()
            if record:
                if "error" in result:
                    record.embedding_status = "error"
                    record.error_message = result["error"]
                    e_log(f"Set status to error: {result['error']}")
                else:
                    record.embedding_status = "done"
                    record.chunks_count = result.get("chunks_added", 0)
                    e_log(f"Set status to done, chunks={record.chunks_count}")
                db.commit()
        finally:
            db.close()
    except Exception as e:
        e_log(f"DB final status update failed: {e}")

    e_log("run_embedding finished")


def e_log(msg: str):
    """Print with flush so Render logs capture every line, even on crash."""
    print(f"[EMBED] {msg}", flush=True)


def embed_in_background(file_id: str, file_path: str):
    """Run embedding in a background thread."""
    import threading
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
    """Remove all vector embeddings for a given file_id from pgvector."""
    from ai_engine.db.vector_store import delete_documents_by_file_id
    return delete_documents_by_file_id(file_id)
