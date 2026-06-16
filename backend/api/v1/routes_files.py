from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from backend.core.auth import get_current_active_user
from backend.db.api.models import UploadedFileModel, UserModel
from backend.db.engine import get_db
from backend.services.file_storage import download_file as storage_download_file, StorageError

router = APIRouter(tags=["Files"])


@router.get("/{file_id}")
async def download_file(
    file_id: str,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_active_user),
):
    """Download the original uploaded file by its ID (JWT required)."""
    record = db.query(UploadedFileModel).filter(UploadedFileModel.id == file_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="File not found")

    try:
        data = storage_download_file(record.file_path)
    except StorageError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="File not found on disk")

    return Response(
        content=data,
        media_type=record.content_type or "application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="{record.original_filename}"',
        },
    )
