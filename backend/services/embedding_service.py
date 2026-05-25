"""Embedding service: manages background embedding of uploaded files."""
import asyncio

from fastapi import status
from fastapi.responses import JSONResponse

from backend.db.api.models import UploadedFileModel
from backend.db.api.sqlite import SessionLocal


def run_embedding(file_id: str, file_path: str):
    """Run embedding in a background thread, updating DB status."""
    db = SessionLocal()
    try:
        record = db.query(UploadedFileModel).filter(UploadedFileModel.id == file_id).first()
        if record:
            record.embedding_status = "processing"
            db.commit()

        from ai_engine.services.rag_service import load_and_embed_file
        result = load_and_embed_file(file_path, file_id)

        record = db.query(UploadedFileModel).filter(UploadedFileModel.id == file_id).first()
        if record:
            if "error" in result:
                record.embedding_status = "error"
                record.error_message = result["error"]
            else:
                record.embedding_status = "done"
            db.commit()
    except Exception as e:
        record = db.query(UploadedFileModel).filter(UploadedFileModel.id == file_id).first()
        if record:
            record.embedding_status = "error"
            record.error_message = str(e)
            db.commit()
    finally:
        db.close()


async def embed_in_background(file_id: str, file_path: str):
    """Run embedding in a thread pool to not block the event loop."""
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, run_embedding, file_id, file_path)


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
