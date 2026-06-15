"""Embedding service: manages background embedding of uploaded files.

Runs embedding in a dedicated subprocess so ONNX model memory is
freed as soon as the worker exits — critical for Render's 512 MB tier.
"""
import subprocess
import sys
import os

from fastapi import status
from fastapi.responses import JSONResponse

from backend.db.api.models import UploadedFileModel
from backend.db.engine import SessionLocal


_WORKER = os.path.join(os.path.dirname(__file__), "../../ai_engine/services/embed_worker.py")


def run_embedding(file_id: str, file_path: str):
    """Run embedding in a subprocess, updating DB status."""
    print(f"[EMBED] Starting embedding for file_id={file_id} path={file_path}")

    db = SessionLocal()
    try:
        record = db.query(UploadedFileModel).filter(UploadedFileModel.id == file_id).first()
        if record:
            record.embedding_status = "processing"
            db.commit()
    finally:
        db.close()

    worker_path = os.path.abspath(_WORKER)
    proc = subprocess.Popen(
        [sys.executable, worker_path, file_id, file_path],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    try:
        stdout, stderr = proc.communicate(timeout=1000)
        retcode = proc.returncode
    except subprocess.TimeoutExpired:
        proc.kill()
        stdout, stderr = proc.communicate()
        print(f"[EMBED] Timeout for file_id={file_id}")
        db = SessionLocal()
        try:
            record = db.query(UploadedFileModel).filter(UploadedFileModel.id == file_id).first()
            if record:
                record.embedding_status = "error"
                record.error_message = "Embedding timed out after 1000 seconds"
                db.commit()
        finally:
            db.close()
        return

    if retcode != 0:
        err = stderr.decode().strip() or "Unknown error"
        print(f"[EMBED] Failed for file_id={file_id} error={err}")
        db = SessionLocal()
        try:
            record = db.query(UploadedFileModel).filter(UploadedFileModel.id == file_id).first()
            if record:
                record.embedding_status = "error"
                record.error_message = err
                db.commit()
        finally:
            db.close()
    else:
        print(f"[EMBED] Finished for file_id={file_id}")


def embed_in_background(file_id: str, file_path: str):
    """Run embedding in a background subprocess."""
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
    """Remove all vector embeddings for a given file_id from pgvector.
    Returns the number of chunks removed."""
    from ai_engine.db.vector_store import delete_documents_by_file_id
    return delete_documents_by_file_id(file_id)
