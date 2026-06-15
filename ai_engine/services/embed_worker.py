"""Standalone subprocess worker for file embedding.

Spawned by embedding_service.py when a file needs embedding.
Runs in its own process so ONNX model memory is freed after completion.
"""
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from dotenv import load_dotenv
load_dotenv()

from ai_engine.services.rag_service import load_and_embed_file
from backend.db.engine import SessionLocal
from backend.db.api.models import UploadedFileModel


def main(file_id: str, file_path: str) -> int:
    db = SessionLocal()
    try:
        record = db.query(UploadedFileModel).filter(UploadedFileModel.id == file_id).first()
        if record:
            record.embedding_status = "processing"
            db.commit()
    finally:
        db.close()

    result = load_and_embed_file(file_path, file_id)

    db = SessionLocal()
    try:
        record = db.query(UploadedFileModel).filter(UploadedFileModel.id == file_id).first()
        if record:
            if "error" in result:
                record.embedding_status = "error"
                record.error_message = result["error"]
            else:
                record.embedding_status = "done"
                record.chunks_count = result.get("chunks_added", 0)
            db.commit()
    finally:
        db.close()

    return 0 if "error" not in result else 1


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: embed_worker.py <file_id> <file_path>", file=sys.stderr)
        sys.exit(1)
    sys.exit(main(sys.argv[1], sys.argv[2]))
