"""Embedding service: manages background embedding of uploaded files."""
import concurrent.futures
import threading

EMBED_TIMEOUT_SECONDS = 1000

from fastapi import status
from fastapi.responses import JSONResponse

from backend.db.api.models import UploadedFileModel
from backend.db.api.sqlite import SessionLocal


def run_embedding(file_id: str, file_path: str):
    """Run embedding in a background thread, updating DB status."""
    print(f"[EMBED] Starting embedding for file_id={file_id} path={file_path}")
    db = SessionLocal()
    try:
        record = db.query(UploadedFileModel).filter(UploadedFileModel.id == file_id).first()
        if record:
            record.embedding_status = "processing"
            db.commit()

        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
            from ai_engine.services.rag_service import load_and_embed_file
            future = executor.submit(load_and_embed_file, file_path, file_id)
            try:
                result = future.result(timeout=EMBED_TIMEOUT_SECONDS)
            except concurrent.futures.TimeoutError:
                print(f"[EMBED] Timeout for file_id={file_id} after {EMBED_TIMEOUT_SECONDS}s")
                record = db.query(UploadedFileModel).filter(UploadedFileModel.id == file_id).first()
                if record:
                    record.embedding_status = "error"
                    record.error_message = f"Embedding timed out after {EMBED_TIMEOUT_SECONDS // 60} minutes"
                    db.commit()
                return

        record = db.query(UploadedFileModel).filter(UploadedFileModel.id == file_id).first()
        if record:
            if "error" in result:
                record.embedding_status = "error"
                record.error_message = result["error"]
                print(f"[EMBED] Failed for file_id={file_id} error={result['error']}")
            else:
                record.embedding_status = "done"
                print(f"[EMBED] Finished for file_id={file_id} chunks={result.get('chunks_added', 0)}")
            db.commit()
    except Exception as e:
        print(f"[EMBED] Exception for file_id={file_id} error={e}")
        record = db.query(UploadedFileModel).filter(UploadedFileModel.id == file_id).first()
        if record:
            record.embedding_status = "error"
            record.error_message = str(e)
            db.commit()
    finally:
        db.close()


def embed_in_background(file_id: str, file_path: str):
    """Run embedding in a detached daemon thread so it doesn't block server reload."""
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
    """Remove all vector embeddings for a given file_id from FAISS.
    Returns the number of chunks removed."""
    from ai_engine.db.vector_store import get_documents_store, save_documents_store

    vector_store = get_documents_store()
    all_docs = vector_store.similarity_search("", k=10000)
    all_docs = [doc for doc in all_docs if not doc.metadata.get("_init")]

    remaining = [doc for doc in all_docs if doc.metadata.get("file_id") != file_id]
    removed = len(all_docs) - len(remaining)

    if removed == 0:
        return 0

    if remaining:
        texts = [doc.page_content for doc in remaining]
        metadatas = [doc.metadata for doc in remaining]
        from ai_engine.db.vector_store import get_embeddings_model
        from langchain_community.vectorstores import FAISS
        new_store = FAISS.from_texts(texts, get_embeddings_model(), metadatas=metadatas)
    else:
        from ai_engine.db.vector_store import get_embeddings_model
        from langchain_community.vectorstores import FAISS
        new_store = FAISS.from_texts(
            texts=[""],
            embedding=get_embeddings_model(),
            metadatas=[{"_init": True}],
        )

    save_documents_store(new_store)
    return removed
