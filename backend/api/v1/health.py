from fastapi import APIRouter
from sqlalchemy import text

from backend.db.engine import SessionLocal

router = APIRouter()


@router.get("")
def health():
    checks = {"status": "ok"}

    # Check database connectivity
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as e:
        checks["database"] = f"error: {str(e)[:80]}"
        checks["status"] = "degraded"

    # Check R2 connectivity (only if configured)
    import os
    if os.getenv("R2_ACCOUNT_ID"):
        try:
            from backend.services.file_storage import _is_r2_configured, _get_r2_client
            if _is_r2_configured():
                client = _get_r2_client()
                bucket = os.getenv("R2_BUCKET_NAME")
                client.head_bucket(Bucket=bucket)
                checks["r2"] = "ok"
        except Exception as e:
            checks["r2"] = f"error: {str(e)[:80]}"
            checks["status"] = "degraded"

    return checks
