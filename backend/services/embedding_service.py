"""Embedding service: manages background embedding of uploaded files.

Runs embedding in a background thread (same process) to keep memory
under Render's 512 MB limit. Uses BAAI/bge-small-en-v1.5 (~17 MB model)
so memory stays well within the limit.
"""
import os
import threading

from fastapi import status
from fastapi.responses import JSONResponse

from backend.db.api.models import UploadedFileModel
from backend.db.engine import SessionLocal
from backend.services.file_storage import download_file, is_r2_configured


def embed_file(file_id: str, file_path: str) -> dict:
    from ai_engine.services.rag_service import load_and_embed_file

    if is_r2_configured():
        _elog("Downloading from R2")
        file_bytes = download_file(file_path)
        _elog(f"Downloaded {len(file_bytes)} bytes")
        filename = os.path.basename(file_path)
        temp_path = os.path.join("/tmp", f"{file_id}_{filename}")
        with open(temp_path, "wb") as f:
            f.write(file_bytes)
        actual_path = temp_path
    else:
        temp_path = None
        actual_path = file_path

    _elog(f"Calling load_and_embed_file for {actual_path}")
    result = load_and_embed_file(actual_path, file_id)
    _elog(f"Result: {result}")

    if temp_path and os.path.exists(temp_path):
        os.remove(temp_path)
        _elog("Cleaned up temp file")

    return result


def run_embedding(file_id: str, file_path: str):
    _elog(f"Starting embedding for file_id={file_id} path={file_path}")

    try:
        db = SessionLocal()
        try:
            record = db.query(UploadedFileModel).filter(UploadedFileModel.id == file_id).first()
            if record:
                record.embedding_status = "processing"
                db.commit()
                _elog("Set DB status to processing")
        finally:
            db.close()
    except Exception as e:
        _elog(f"DB status update failed: {e}")
        return

    try:
        result = embed_file(file_id, file_path)
    except Exception as e:
        _elog(f"embed_file raised: {e}")
        import traceback
        traceback.print_exc()
        result = {"error": str(e)}

    try:
        db = SessionLocal()
        try:
            record = db.query(UploadedFileModel).filter(UploadedFileModel.id == file_id).first()
            if record:
                if "error" in result:
                    record.embedding_status = "error"
                    record.error_message = result["error"]
                    _elog(f"Set status to error: {result['error']}")
                else:
                    record.embedding_status = "done"
                    record.chunks_count = result.get("chunks_added", 0)
                    _elog(f"Set status to done, chunks={record.chunks_count}")
                db.commit()
        finally:
            db.close()
    except Exception as e:
        _elog(f"DB final status update failed: {e}")

    _elog("run_embedding finished")


def _elog(msg: str):
    print(f"[EMBED] {msg}", flush=True)


def embed_in_background(file_id: str, file_path: str):
    t = threading.Thread(target=run_embedding, args=(file_id, file_path), daemon=True)
    t.start()


def preload_embedding_model():
    """Pre-load the embedding model at startup to avoid OOM spikes later."""
    from ai_engine.db.vector_store import get_embeddings_model
    try:
        _elog("Pre-loading embedding model at startup...")
        get_embeddings_model()
        _elog("Embedding model pre-loaded successfully")
    except Exception as e:
        _elog(f"Failed to pre-load embedding model: {e}")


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
