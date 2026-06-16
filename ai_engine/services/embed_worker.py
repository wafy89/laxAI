"""Standalone subprocess worker for file embedding.

Spawne!d by embedding_service.py when a file needs embedding.
Runs in its own process so ONNX model memory is freed after completion.
"""
import sys
import os

# Limit ONNX runtime threads to 1 to keep memory under 512 MB
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from dotenv import load_dotenv
load_dotenv()

from ai_engine.services.rag_service import load_and_embed_file
from backend.db.engine import SessionLocal
from backend.db.api.models import UploadedFileModel
from backend.services.file_storage import download_file, is_r2_configured


def pw(msg: str):
    """Print with flush so Render logs capture every line."""
    print(f"[EMBED_WORKER] {msg}", flush=True)


def main(file_id: str, file_path: str) -> int:
    pw(f"Starting file_id={file_id} path={file_path}")

    db = SessionLocal()
    try:
        record = db.query(UploadedFileModel).filter(UploadedFileModel.id == file_id).first()
        if record:
            record.embedding_status = "processing"
            db.commit()
            pw("Set status to processing")
        else:
            pw("File record not found")
    finally:
        db.close()

    temp_path = None
    if is_r2_configured():
        pw(f"R2 configured, downloading from R2: {file_path}")
        file_bytes = download_file(file_path)
        pw(f"Downloaded {len(file_bytes)} bytes from R2")
        filename = os.path.basename(file_path)
        temp_path = os.path.join("/tmp", f"{file_id}_{filename}")
        with open(temp_path, "wb") as f:
            f.write(file_bytes)
        actual_path = temp_path
        pw(f"Saved to temp file: {actual_path}")
    else:
        actual_path = file_path
        pw(f"Local mode, using path: {actual_path}")

    try:
        pw(f"Calling load_and_embed_file for {actual_path}")
        result = load_and_embed_file(actual_path, file_id)
        pw(f"load_and_embed_file returned: {result}")
    except Exception as e:
        pw(f"Exception in load_and_embed_file: {e}")
        import traceback
        traceback.print_exc()
        result = {"error": str(e)}
    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)
            pw(f"Cleaned up temp file: {temp_path}")

    db = SessionLocal()
    try:
        record = db.query(UploadedFileModel).filter(UploadedFileModel.id == file_id).first()
        if record:
            if "error" in result:
                record.embedding_status = "error"
                record.error_message = result["error"]
                pw(f"Set status to error: {result['error']}")
            else:
                record.embedding_status = "done"
                record.chunks_count = result.get("chunks_added", 0)
                pw(f"Set status to done, chunks={record.chunks_count}")
            db.commit()
    finally:
        db.close()

    return 0 if "error" not in result else 1


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: embed_worker.py <file_id> <file_path>", file=sys.stderr)
        sys.exit(1)
    sys.exit(main(sys.argv[1], sys.argv[2]))
