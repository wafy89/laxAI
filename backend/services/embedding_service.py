"""Embedding service: manages background embedding of uploaded files.

Uses a subprocess so ONNX/FastEmbed memory is isolated from the main
Uvicorn process — critical for Render's 512 MB tier.

The main process never imports FastEmbed/ONNX (lazy imports only in
the subprocess), keeping its memory footprint under 150 MB.
"""
import os
import subprocess
import sys

from fastapi import status
from fastapi.responses import JSONResponse

from backend.db.api.models import UploadedFileModel
from backend.db.engine import SessionLocal


_WORKER = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "../../ai_engine/services/embed_worker.py")
)


def run_embedding(file_id: str, file_path: str):
    _log(f"Starting embedding for file_id={file_id} path={file_path}")

    db = SessionLocal()
    try:
        record = db.query(UploadedFileModel).filter(UploadedFileModel.id == file_id).first()
        if record:
            record.embedding_status = "processing"
            db.commit()
            _log("Set status to processing in DB")
    except Exception as e:
        _log(f"DB status update failed: {e}")
    finally:
        db.close()

    _log(f"Spawning: {sys.executable} {_WORKER} {file_id} {file_path}")
    proc = subprocess.Popen([sys.executable, _WORKER, file_id, file_path])

    try:
        retcode = proc.wait(timeout=600)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
        _log(f"Subprocess timed out for file_id={file_id}")
        db = SessionLocal()
        try:
            record = db.query(UploadedFileModel).filter(UploadedFileModel.id == file_id).first()
            if record:
                record.embedding_status = "error"
                record.error_message = "Embedding timed out after 600 seconds"
                db.commit()
        finally:
            db.close()
        return

    if retcode != 0:
        _log(f"Subprocess exited with code {retcode} for file_id={file_id}")
    else:
        _log(f"Subprocess finished successfully for file_id={file_id}")


def _log(msg: str):
    print(f"[EMBED] {msg}", flush=True)


def embed_in_background(file_id: str, file_path: str):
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
    from ai_engine.db.vector_store import delete_documents_by_file_id
    return delete_documents_by_file_id(file_id)
